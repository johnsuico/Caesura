from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("events", views.EventViewSet, basename="event")
router.register("attendance", views.AttendanceRecordViewSet, basename="attendance")

urlpatterns = [path("", include(router.urls))]
