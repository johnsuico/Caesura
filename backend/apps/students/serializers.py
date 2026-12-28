from rest_framework import serializers

from .models import Student


class StudentSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField(read_only=True)
    grade_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Student
        fields = [
            "id",
            "user",
            "school",
            "first_name",
            "last_name",
            "full_name",
            "grade",
            "grade_display",
            "instrument",
            "section",
            "email",
            "phone",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip()

    def get_grade_display(self, obj):
        return obj.get_grade_display()

    def validate_grade(self, value):
        if value not in (9, 10, 11, 12):
            raise serializers.ValidationError("Grade must be 9, 10, 11, or 12.")
        return value
