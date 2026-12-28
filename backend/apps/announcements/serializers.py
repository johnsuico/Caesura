from rest_framework import serializers

from .models import Announcement


class AnnouncementSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField(read_only=True)
    audience_label = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Announcement
        fields = [
            "id",
            "school",
            "author",
            "author_name",
            "title",
            "body",
            "audience_type",
            "audience_target",
            "ensemble",
            "audience_label",
            "is_pinned",
            "published_at",
            "expires_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "author",
            "author_name",
            "audience_label",
            "created_at",
            "updated_at",
        ]

    def get_author_name(self, obj):
        if obj.author_id:
            return obj.author.get_full_name() or obj.author.username
        return None

    def get_audience_label(self, obj):
        if obj.audience_type == Announcement.Audience.ALL:
            return "All students"
        if obj.audience_type == Announcement.Audience.ENSEMBLE:
            return f"Ensemble: {obj.ensemble.name}" if obj.ensemble_id else "Ensemble (deleted)"
        return f"{obj.get_audience_type_display()}: {obj.audience_target or '?'}"

    def validate(self, attrs):
        audience = attrs.get(
            "audience_type", getattr(self.instance, "audience_type", Announcement.Audience.ALL)
        )
        target = attrs.get("audience_target", getattr(self.instance, "audience_target", ""))
        ensemble = attrs.get("ensemble", getattr(self.instance, "ensemble", None))
        published_at = attrs.get("published_at", getattr(self.instance, "published_at", None))
        expires_at = attrs.get("expires_at", getattr(self.instance, "expires_at", None))
        if audience == Announcement.Audience.ALL:
            if target:
                raise serializers.ValidationError(
                    {"audience_target": "Must be blank for audience_type 'all'."}
                )
            if ensemble is not None:
                raise serializers.ValidationError(
                    {"ensemble": "Must be blank for audience_type 'all'."}
                )
        elif audience == Announcement.Audience.GRADE:
            if ensemble is not None:
                raise serializers.ValidationError(
                    {"ensemble": "Only valid when audience_type is 'ensemble'."}
                )
            try:
                grade = int(target)
            except (TypeError, ValueError):
                raise serializers.ValidationError(
                    {"audience_target": "Grade audience needs a grade number, e.g. '11'."}
                )
            if grade not in (9, 10, 11, 12):
                raise serializers.ValidationError(
                    {"audience_target": "Grade must be 9, 10, 11, or 12."}
                )
        elif audience == Announcement.Audience.SECTION:
            if ensemble is not None:
                raise serializers.ValidationError(
                    {"ensemble": "Only valid when audience_type is 'ensemble'."}
                )
            if not target:
                raise serializers.ValidationError(
                    {"audience_target": "Section audience needs a section name, e.g. 'Brass'."}
                )
        elif audience == Announcement.Audience.ENSEMBLE:
            if target:
                raise serializers.ValidationError(
                    {
                        "audience_target": "Use 'ensemble', not 'audience_target', for ensemble posts."
                    }
                )
            if ensemble is None:
                raise serializers.ValidationError(
                    {"ensemble": "Ensemble audience needs an 'ensemble' id."}
                )
        school = attrs.get("school", getattr(self.instance, "school", None))
        if school and ensemble is not None and ensemble.school_id != school.id:
            raise serializers.ValidationError(
                {"ensemble": "Ensemble belongs to a different school."}
            )
        if published_at and expires_at and expires_at <= published_at:
            raise serializers.ValidationError({"expires_at": "Must be after published_at."})
        return attrs
