from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("sections", views.SectionViewSet, basename="section")
router.register("ensembles", views.EnsembleViewSet, basename="ensemble")
router.register("student-ensembles", views.StudentEnsembleViewSet, basename="student-ensemble")

urlpatterns = [path("", include(router.urls))]
