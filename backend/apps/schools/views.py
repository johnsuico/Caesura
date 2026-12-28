from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import IsDirector

from .models import School, SchoolYear
from .serializers import SchoolSerializer, SchoolYearSerializer


class SchoolViewSet(viewsets.ModelViewSet):
    queryset = School.objects.all()
    serializer_class = SchoolSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirector()]
        return [IsAuthenticated()]


class SchoolYearViewSet(viewsets.ModelViewSet):
    queryset = SchoolYear.objects.select_related("school").all()
    serializer_class = SchoolYearSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirector()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        school_id = self.request.query_params.get("school")
        if school_id:
            qs = qs.filter(school_id=school_id)
        return qs
