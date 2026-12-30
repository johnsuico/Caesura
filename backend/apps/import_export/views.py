"""CSV import & export views (SPEC.md section 5.8, Phase 1B Slice 7).

Staff-only endpoints: templates (field metadata + sample CSV), preview (pure
validation, no writes), commit (atomic upsert of only the valid rows), and
export (CSV download). All parsing/validation/upsert logic lives in
``services.py``; these views only translate HTTP <-> service calls and map
``ImportExportError`` onto the right status code.
"""

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsDirectorOrAssistant
from apps.schools.models import School, SchoolYear

from . import services
from .services import IMPORT_KINDS, ImportExportError

BOM = "\ufeff"


class _ImportExportView(APIView):
    """Staff-only base: directors and assistants / section leaders (D26)."""

    permission_classes = [IsAuthenticated, IsDirectorOrAssistant]

    def handle_exception(self, exc):
        # ImportExportError is raised by the service layer; translate it into
        # the documented HTTP error shape instead of letting DRF 500 on it.
        if isinstance(exc, ImportExportError):
            return Response({"detail": exc.message}, status=exc.status_code)
        return super().handle_exception(exc)


def _kind_param(request):
    """The ``kind`` query/form parameter (templates & export use the query
    string, preview & commit the multipart body)."""
    value = request.data.get("kind")
    if value in (None, ""):
        value = request.query_params.get("kind")
    return (value or "").strip()


def _resolve_school(request):
    """Optional ``school`` param; defaults to the caller's school. 400 when
    neither is available."""
    raw = request.data.get("school")
    if raw in (None, ""):
        raw = request.query_params.get("school")
    if raw not in (None, ""):
        try:
            return School.objects.get(pk=int(raw))
        except (School.DoesNotExist, ValueError, TypeError):
            raise ImportExportError("Unknown school id.") from None
    school = request.user.school
    if school is None:
        raise ImportExportError(
            "No school was given and the current user has no school."
        )
    return school


def _read_upload(request):
    """Raw bytes of the uploaded ``file`` field, enforcing the guards."""
    upload = request.data.get("file")
    if upload is None or not hasattr(upload, "read"):
        raise ImportExportError("A CSV file is required (form field 'file').")
    data = upload.read()
    if len(data) > services.MAX_UPLOAD_BYTES:
        raise ImportExportError(
            "The uploaded file is larger than the 5 MB limit.", status_code=413
        )
    return data


def _require_import_kind(request):
    kind = _kind_param(request)
    if kind not in IMPORT_KINDS:
        raise ImportExportError(
            f"Unknown or missing kind '{kind}'. Valid kinds: {', '.join(IMPORT_KINDS)}."
        )
    return kind


class TemplateView(_ImportExportView):
    """GET /api/import-export/templates/?kind=students|inventory|music"""

    def get(self, request):
        kind = _kind_param(request)
        payload = services.templates_for(kind)  # raises 400 for unknown/missing
        return Response(payload)


class PreviewView(_ImportExportView):
    """POST /api/import-export/preview/ (multipart: kind, file, school?).

    Pure validation — never writes to the database."""

    def post(self, request):
        kind = _require_import_kind(request)
        data = _read_upload(request)
        school = _resolve_school(request)
        result = services.preview_csv(data, kind)
        result["school"] = school.id
        result["preview"] = [
            services._cleaned_to_serializable(row) for row in result["preview"]
        ]
        return Response(result)


class CommitView(_ImportExportView):
    """POST /api/import-export/commit/ (multipart: kind, file, school?).

    Re-validates server-side, then upserts only the valid rows inside one
    transaction. Invalid rows are skipped and reported."""

    def post(self, request):
        kind = _require_import_kind(request)
        data = _read_upload(request)
        school = _resolve_school(request)
        valid_rows, errors = services.commit_preview(data, kind, school)
        skipped = len({error["row"] for error in errors})
        total_rows = len(valid_rows) + skipped
        commit = services.COMMITTERS[kind]
        with transaction.atomic():
            created, updated = commit(school, valid_rows)
        return Response(
            {
                "kind": kind,
                "school": school.id,
                "total_rows": total_rows,
                "created": created,
                "updated": updated,
                "skipped": skipped,
                "errors": errors,
            }
        )


class ExportView(_ImportExportView):
    """GET /api/import-export/export/?kind=...&school=&school_year=

    Returns a UTF-8 (BOM) CSV attachment; never paginated."""

    def get(self, request):
        kind = (request.query_params.get("kind") or "").strip()
        school = _resolve_school(request)
        raw_year = (request.query_params.get("school_year") or "").strip()
        school_year = None
        if raw_year:
            try:
                school_year = SchoolYear.objects.get(pk=int(raw_year))
            except (SchoolYear.DoesNotExist, ValueError, TypeError):
                raise ImportExportError("Unknown school_year id.") from None
            if school_year.school_id != school.id:
                raise ImportExportError(
                    "That school year does not belong to the selected school."
                )
        text = services.export_csv(kind, school, school_year)
        filename = f"caesura-{kind}-{timezone.localdate().isoformat()}.csv"
        response = HttpResponse(BOM + text, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response