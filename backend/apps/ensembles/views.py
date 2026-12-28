from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import IsDirectorOrAssistant
from apps.accounts.scoping import visible_student_ids

from .models import Ensemble, Section, StudentEnsemble
from .serializers import EnsembleSerializer, SectionSerializer, StudentEnsembleSerializer


def _write_permissions(view):
    if view.action in ("create", "update", "partial_update", "destroy"):
        return [IsDirectorOrAssistant()]
    return [IsAuthenticated()]


class SectionViewSet(viewsets.ModelViewSet):
    queryset = Section.objects.all()
    serializer_class = SectionSerializer

    def get_permissions(self):
        return _write_permissions(self)

    def get_queryset(self):
        qs = super().get_queryset()
        for param in ("school", "is_active"):
            value = self.request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        return qs


class EnsembleViewSet(viewsets.ModelViewSet):
    queryset = Ensemble.objects.select_related("school", "section").all()
    serializer_class = EnsembleSerializer

    def get_permissions(self):
        return _write_permissions(self)

    def get_queryset(self):
        qs = super().get_queryset()
        for param in ("school", "section", "is_active"):
            value = self.request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        return qs


class StudentEnsembleViewSet(viewsets.ModelViewSet):
    queryset = StudentEnsemble.objects.select_related(
        "student", "ensemble", "school_year", "section"
    ).all()
    serializer_class = StudentEnsembleSerializer

    def get_permissions(self):
        return _write_permissions(self)

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = visible_student_ids(self.request.user)
        if allowed is not None:
            qs = qs.filter(student_id__in=allowed)
        for param in ("student", "ensemble", "school_year", "section", "role", "is_active"):
            value = self.request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        return qs
