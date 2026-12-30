from django.contrib import admin
from django.urls import include, path
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        return Response({"status": "ok", "service": "caesura-core-backend"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.schools.urls")),
    path("api/", include("apps.students.urls")),
    path("api/", include("apps.ensembles.urls")),
    path("api/", include("apps.events.urls")),
    path("api/", include("apps.inventory.urls")),
    path("api/", include("apps.fees.urls")),
    path("api/", include("apps.music.urls")),
    path("api/", include("apps.announcements.urls")),
    path("api/", include("apps.dashboard.urls")),
    path("api/", include("apps.import_export.urls")),
]
