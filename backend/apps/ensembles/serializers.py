from rest_framework import serializers

from .models import Ensemble, Section, StudentEnsemble


class SectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Section
        fields = [
            "id",
            "school",
            "name",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class EnsembleSerializer(serializers.ModelSerializer):
    section_name = serializers.CharField(source="section.name", read_only=True, default=None)

    class Meta:
        model = Ensemble
        fields = [
            "id",
            "school",
            "name",
            "section",
            "section_name",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        school = attrs.get("school", getattr(self.instance, "school", None))
        section = attrs.get("section", getattr(self.instance, "section", None))
        if section is not None and school is not None and section.school_id != school.id:
            raise serializers.ValidationError(
                "Section and ensemble must belong to the same school."
            )
        return attrs


class StudentEnsembleSerializer(serializers.ModelSerializer):
    student_full_name = serializers.SerializerMethodField(read_only=True)
    ensemble_name = serializers.CharField(source="ensemble.name", read_only=True)
    school_year_label = serializers.CharField(source="school_year.label", read_only=True)
    section_name = serializers.CharField(source="section.name", read_only=True, default=None)

    class Meta:
        model = StudentEnsemble
        fields = [
            "id",
            "student",
            "student_full_name",
            "ensemble",
            "ensemble_name",
            "school_year",
            "school_year_label",
            "section",
            "section_name",
            "role",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_student_full_name(self, obj):
        return f"{obj.student.first_name} {obj.student.last_name}".strip()

    def validate(self, attrs):
        student = attrs.get("student", getattr(self.instance, "student", None))
        ensemble = attrs.get("ensemble", getattr(self.instance, "ensemble", None))
        school_year = attrs.get("school_year", getattr(self.instance, "school_year", None))
        section = attrs.get("section", getattr(self.instance, "section", None))
        if student is not None and ensemble is not None and student.school_id != ensemble.school_id:
            raise serializers.ValidationError(
                "Student and ensemble must belong to the same school."
            )
        if (
            student is not None
            and school_year is not None
            and student.school_id != school_year.school_id
        ):
            raise serializers.ValidationError(
                "Student and school year must belong to the same school."
            )
        if section is not None and student is not None and section.school_id != student.school_id:
            raise serializers.ValidationError("Section and student must belong to the same school.")
        return attrs
