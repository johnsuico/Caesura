from django.db.models import Count
from rest_framework import viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import IsDirectorOrAssistant

from .models import MusicPart, MusicSelection, Setlist, SetlistItem
from .serializers import (
    MusicPartSerializer,
    MusicSelectionSerializer,
    SetlistItemSerializer,
    SetlistSerializer,
)


class StaffWriteViewSet(viewsets.ModelViewSet):
    """Library and setlists are shared reference data: any authenticated
    user may read; only staff may write."""

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]


class MusicSelectionViewSet(StaffWriteViewSet):
    queryset = (
        MusicSelection.objects.prefetch_related("parts")
        .annotate(part_count=Count("parts", distinct=True))
        .all()
    )
    serializer_class = MusicSelectionSerializer
    # Multipart so staff can attach score PDFs (D28); JSON/Form still work.
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["school", "grade_level", "publisher"]
    search_fields = ["title", "composer", "arranger", "publisher"]


class MusicPartViewSet(StaffWriteViewSet):
    queryset = MusicPart.objects.select_related("selection").all()
    serializer_class = MusicPartSerializer
    filterset_fields = ["selection", "instrument"]
    search_fields = ["instrument", "location"]


class SetlistViewSet(StaffWriteViewSet):
    queryset = (
        Setlist.objects.select_related("event", "school")
        .annotate(item_count=Count("items", distinct=True))
        .all()
    )
    serializer_class = SetlistSerializer
    filterset_fields = ["school", "event"]
    search_fields = ["title", "event__title"]


class SetlistItemViewSet(StaffWriteViewSet):
    queryset = SetlistItem.objects.select_related("setlist", "selection").all()
    serializer_class = SetlistItemSerializer
    filterset_fields = ["setlist", "selection", "order"]
    search_fields = ["selection__title"]
