import os

from rest_framework import serializers

from .models import MusicPart, MusicSelection, Setlist, SetlistItem

#: Hard cap on attached score PDFs (D28).
MAX_PDF_BYTES = 25 * 1024 * 1024  # 25 MB


class MusicPartSerializer(serializers.ModelSerializer):
    class Meta:
        model = MusicPart
        fields = [
            "id",
            "selection",
            "instrument",
            "copies",
            "location",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_copies(self, value):
        if value < 1:
            raise serializers.ValidationError("Copies must be at least 1.")
        return value


class MusicSelectionSerializer(serializers.ModelSerializer):
    parts = MusicPartSerializer(many=True, read_only=True)
    part_count = serializers.SerializerMethodField()
    pdf_filename = serializers.SerializerMethodField()
    pdf_url = serializers.SerializerMethodField()

    class Meta:
        model = MusicSelection
        fields = [
            "id",
            "school",
            "title",
            "composer",
            "arranger",
            "grade_level",
            "duration_seconds",
            "publisher",
            "storage_location",
            "notes",
            "pdf_file",
            "pdf_filename",
            "pdf_url",
            "part_count",
            "parts",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "part_count",
            "parts",
            "pdf_filename",
            "pdf_url",
            "created_at",
            "updated_at",
        ]

    def get_part_count(self, obj):
        annotated = getattr(obj, "part_count", None)
        if annotated is not None:
            return annotated
        return obj.parts.count()

    def get_pdf_filename(self, obj):
        if not obj.pdf_file:
            return None
        return os.path.basename(obj.pdf_file.name)

    def get_pdf_url(self, obj):
        if not obj.pdf_file:
            return None
        # Request-relative (e.g. /media/music_pdfs/2026/12/score.pdf).
        return obj.pdf_file.url

    def validate_pdf_file(self, value):
        """PDF-only, <= 25 MB (D28). The model's FileExtensionValidator is
        also in play via the generated field; this check additionally covers
        the declared content type and the size cap."""
        if value is None:
            return value
        name = getattr(value, "name", "") or ""
        extension = os.path.splitext(name)[1].lower().lstrip(".")
        if extension != "pdf":
            raise serializers.ValidationError("Only PDF files can be attached.")
        content_type = getattr(value, "content_type", None)
        if content_type and content_type != "application/pdf":
            raise serializers.ValidationError("Only PDF files can be attached.")
        size = getattr(value, "size", None)
        if size is not None and size > MAX_PDF_BYTES:
            raise serializers.ValidationError("PDF files must be 25 MB or smaller.")
        return value


class SetlistSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="event.title", read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Setlist
        fields = [
            "id",
            "school",
            "event",
            "event_title",
            "title",
            "notes",
            "item_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "event_title", "item_count", "created_at", "updated_at"]

    def get_item_count(self, obj):
        annotated = getattr(obj, "item_count", None)
        if annotated is not None:
            return annotated
        return obj.items.count()

    def validate(self, attrs):
        school = attrs.get("school", getattr(self.instance, "school", None))
        event = attrs.get("event", getattr(self.instance, "event", None))
        if school and event and school.id != event.school_id:
            raise serializers.ValidationError("Event belongs to a different school.")
        return attrs


class SetlistItemSerializer(serializers.ModelSerializer):
    selection_title = serializers.CharField(source="selection.title", read_only=True)
    setlist_title = serializers.CharField(source="setlist.title", read_only=True)

    class Meta:
        model = SetlistItem
        fields = [
            "id",
            "setlist",
            "setlist_title",
            "selection",
            "selection_title",
            "order",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "setlist_title", "selection_title", "created_at", "updated_at"]

    def validate(self, attrs):
        setlist = attrs.get("setlist", getattr(self.instance, "setlist", None))
        selection = attrs.get("selection", getattr(self.instance, "selection", None))
        if setlist and selection and setlist.school_id != selection.school_id:
            raise serializers.ValidationError(
                "Selection belongs to a different school than the setlist."
            )
        return attrs
