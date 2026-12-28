from django.db.models import Q
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import IsDirectorOrAssistant

from .models import Student
from .serializers import StudentSerializer


class StudentViewSet(viewsets.ModelViewSet):
    queryset = Student.objects.select_related("school", "user").all()
    serializer_class = StudentSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # Students only ever see their own record.
        if (
            user.is_authenticated
            and user.role == user.Role.STUDENT
            and hasattr(user, "student_profile")
        ):
            return qs.filter(pk=user.student_profile.pk)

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
