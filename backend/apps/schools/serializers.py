from rest_framework import serializers

from .models import School, SchoolYear


class SchoolSerializer(serializers.ModelSerializer):
    class Meta:
        model = School
        fields = [
            "id",
            "name",
            "short_name",
            "city",
            "state",
            "zip_code",
            "contact_email",
            "contact_phone",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SchoolYearSerializer(serializers.ModelSerializer):
    label = serializers.ReadOnlyField()

    class Meta:
        model = SchoolYear
        fields = [
            "id",
            "school",
            "start_year",
            "label",
            "is_current",
            "start_date",
            "end_date",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "label", "created_at", "updated_at"]
