from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("schools", views.SchoolViewSet, basename="school")
router.register("school-years", views.SchoolYearViewSet, basename="school-year")

urlpatterns = [path("", include(router.urls))]
