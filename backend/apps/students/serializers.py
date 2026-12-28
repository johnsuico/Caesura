from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Student, StudentGuardian

User = get_user_model()


class StudentGuardianSerializer(serializers.ModelSerializer):
    student_full_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = StudentGuardian
        fields = [
            "id",
            "student",
            "student_full_name",
            "user",
            "name",
            "relationship",
            "email",
            "phone",
            "is_primary",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_student_full_name(self, obj):
        return f"{obj.student.first_name} {obj.student.last_name}".strip()

    def validate_user(self, value):
        if value is not None and value.role != User.Role.PARENT:
            raise serializers.ValidationError("A linked guardian user must have role 'parent'.")
        return value

    def validate(self, attrs):
        if attrs.get("is_primary"):
            student = attrs.get("student", getattr(self.instance, "student", None))
            others = StudentGuardian.objects.filter(student=student, is_primary=True)
            if self.instance:
                others = others.exclude(pk=self.instance.pk)
            if others.exists():
                raise serializers.ValidationError(
                    "This student already has a primary guardian contact."
                )
        return attrs


class StudentSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField(read_only=True)
    grade_display = serializers.SerializerMethodField(read_only=True)
    guardian_contacts = StudentGuardianSerializer(source="guardian_links", many=True, read_only=True)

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
            "date_of_birth",
            "address",
            "emergency_contact_name",
            "emergency_contact_phone",
            "notes",
            "guardian_contacts",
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
