from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("music-selections", views.MusicSelectionViewSet, basename="music-selection")
router.register("music-parts", views.MusicPartViewSet, basename="music-part")
router.register("setlists", views.SetlistViewSet, basename="setlist")
router.register("setlist-items", views.SetlistItemViewSet, basename="setlist-item")

urlpatterns = [path("", include(router.urls))]
