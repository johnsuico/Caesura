from django.db.models import Q
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import IsDirectorOrAssistant
from apps.accounts.scoping import visible_student_ids

from .models import Student, StudentGuardian
from .serializers import StudentGuardianSerializer, StudentSerializer


class StudentViewSet(viewsets.ModelViewSet):
    queryset = (
        Student.objects.select_related("school", "user")
        .prefetch_related("guardian_links")
        .all()
    )
    serializer_class = StudentSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        # Students see only themselves; parents only their linked children.
        allowed = visible_student_ids(self.request.user)
        if allowed is not None:
            qs = qs.filter(pk__in=allowed)

        ensemble = self.request.query_params.get("ensemble")
        if ensemble:
            qs = qs.filter(memberships__ensemble_id=ensemble).distinct()
        school_year = self.request.query_params.get("school_year")
        if school_year:
            qs = qs.filter(memberships__school_year_id=school_year).distinct()
        for param in ("grade", "instrument", "section", "school", "is_active"):
            value = self.request.query_params.get(param)
            if value:
                qs = qs.filter(
                    **{f"{param}__iexact" if param in ("instrument", "section") else param: value}
                )
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(Q(first_name__icontains=search) | Q(last_name__icontains=search))
        return qs


class StudentGuardianViewSet(viewsets.ModelViewSet):
    queryset = StudentGuardian.objects.select_related("student", "user").all()
    serializer_class = StudentGuardianSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = visible_student_ids(self.request.user)
        if allowed is not None:
            qs = qs.filter(student_id__in=allowed)
        for param in ("student", "user", "is_primary", "relationship"):
            value = self.request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(name__icontains=search) | Q(email__icontains=search) | Q(phone__icontains=search)
            )
        return qs
