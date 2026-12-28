from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsDirectorOrAssistant
from apps.accounts.scoping import visible_student_ids
from apps.students.models import Student

from .models import AttendanceRecord, Event
from .serializers import (
    AttendanceMarkSerializer,
    AttendanceRecordSerializer,
    EventSerializer,
)

STATUSES = [s.value for s in AttendanceRecord.Status]


class EventViewSet(viewsets.ModelViewSet):
    """Schedule is shared: any authenticated user can read events."""

    queryset = Event.objects.select_related("school", "school_year", "ensemble").all()
    serializer_class = EventSerializer
    search_fields = ["title", "location"]
    filterset_fields = ["school", "school_year", "ensemble", "event_type", "requires_uniform"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        start = self.request.query_params.get("from")
        end = self.request.query_params.get("to")
        if start:
            qs = qs.filter(starts_at__gte=start)
        if end:
            qs = qs.filter(starts_at__lte=end)
        upcoming = self.request.query_params.get("upcoming")
        if upcoming in ("1", "true"):
            qs = qs.filter(starts_at__gte=timezone.now())
        return qs


class AttendanceRecordViewSet(viewsets.ModelViewSet):
    queryset = AttendanceRecord.objects.select_related("event", "student", "recorded_by").all()
    serializer_class = AttendanceRecordSerializer
    filterset_fields = ["event", "student", "status", "recorded_by"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy", "mark"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        visible = visible_student_ids(user)
        if visible is None:
            return qs
        if not visible:
            return qs.none()
        return qs.filter(student_id__in=visible)

    @action(detail=False, methods=["post"], url_path="mark")
    def mark(self, request):
        """Bulk upsert attendance marks for one event (staff only).

        Body: {"event": id, "records": [{"student": id, "status": ..., "note": ...}]}
        """
        serializer = AttendanceMarkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = serializer.validated_data["event"]
        items = serializer.validated_data["records"]
        students = {s.pk: s for s in Student.objects.filter(pk__in=[i["student"] for i in items])}
        missing = [i["student"] for i in items if i["student"] not in students]
        if missing:
            return Response({"detail": f"Unknown student ids: {missing}"}, status=400)
        wrong_school = [
            i["student"] for i in items if students[i["student"]].school_id != event.school_id
        ]
        if wrong_school:
            return Response({"detail": f"Students from another school: {wrong_school}"}, status=400)
        results = []
        for item in items:
            record, _created = AttendanceRecord.objects.update_or_create(
                event=event,
                student_id=item["student"],
                defaults={
                    "status": item["status"],
                    "note": item.get("note", ""),
                    "recorded_by": request.user,
                },
            )
            results.append(AttendanceRecordSerializer(record).data)
        return Response(results, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        """Season attendance aggregated from AttendanceRecord rows.

        Query params: school_year (required), section (optional, matches
        Student.section snapshot), ensemble (optional, via StudentEnsemble
        membership for that school year).
        Non-staff callers only ever see their own scoped students.
        """
        school_year = request.query_params.get("school_year")
        if not school_year:
            return Response({"detail": "school_year query param is required."}, status=400)
        qs = AttendanceRecord.objects.filter(event__school_year_id=school_year)
        visible = visible_student_ids(request.user)
        if visible is None:
            pass
        elif not visible:
            qs = qs.none()
        else:
            qs = qs.filter(student_id__in=visible)
        section = request.query_params.get("section")
        if section:
            qs = qs.filter(student__section=section)
        ensemble = request.query_params.get("ensemble")
        if ensemble:
            qs = qs.filter(
                student__memberships__ensemble_id=ensemble,
                student__memberships__school_year_id=school_year,
            )
        qs = qs.values("student_id").annotate(
            **{f"{s}_count": Count("id", filter=Q(status=s)) for s in STATUSES},
            total=Count("id"),
        )
        student_map = {
            s.pk: s
            for s in Student.objects.filter(pk__in=[row["student_id"] for row in qs]).only(
                "id", "first_name", "last_name", "grade", "section", "instrument"
            )
        }
        by_student = []
        for row in qs:
            student = student_map.get(row["student_id"])
            if student is None:
                continue
            counts = {s: row[f"{s}_count"] for s in STATUSES}
            total = row["total"]
            by_student.append(
                {
                    "student": row["student_id"],
                    "full_name": f"{student.first_name} {student.last_name}",
                    "grade": student.grade,
                    "section": student.section,
                    "instrument": student.instrument,
                    **counts,
                    "total": total,
                    "present_pct": round(counts["present"] / total * 100, 1) if total else None,
                }
            )
        by_student.sort(key=lambda r: r["full_name"])
        by_section = {}
        for row in by_student:
            bucket = by_section.setdefault(
                row["section"] or "Unassigned",
                {s: 0 for s in STATUSES} | {"total": 0, "students": 0},
            )
            for s in STATUSES:
                bucket[s] += row[s]
            bucket["total"] += row["total"]
            bucket["students"] += 1
        return Response(
            {
                "school_year": int(school_year),
                "section": section or None,
                "ensemble": ensemble or None,
                "by_student": by_student,
                "by_section": [{"section": k, **v} for k, v in sorted(by_section.items())],
            }
        )
