from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import StudentGuardianViewSet, StudentViewSet

router = DefaultRouter()
router.register("students", StudentViewSet, basename="student")
router.register("guardian-contacts", StudentGuardianViewSet, basename="guardian-contact")

urlpatterns = [path("", include(router.urls))]
