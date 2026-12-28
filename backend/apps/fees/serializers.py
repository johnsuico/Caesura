from decimal import Decimal

from rest_framework import serializers

from .models import FeeCategory, Payment, StudentFee


class FeeCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeCategory
        fields = ["id", "school", "name", "description", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class StudentFeeSerializer(serializers.ModelSerializer):
    student_full_name = serializers.CharField(source="student.full_name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    school_year_label = serializers.CharField(source="school_year.label", read_only=True)
    paid_amount = serializers.SerializerMethodField()
    balance = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = StudentFee
        fields = [
            "id",
            "student",
            "student_full_name",
            "category",
            "category_name",
            "school_year",
            "school_year_label",
            "amount",
            "due_date",
            "notes",
            "paid_amount",
            "balance",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "student_full_name",
            "category_name",
            "school_year_label",
            "paid_amount",
            "balance",
            "status",
            "created_at",
            "updated_at",
        ]

    def get_paid_amount(self, obj):
        return obj.total_paid()

    def get_balance(self, obj):
        return obj.balance

    def get_status(self, obj):
        return obj.fee_status

    def validate_amount(self, value):
        if value < Decimal("0.00"):
            raise serializers.ValidationError("Amount must not be negative.")
        return value

    def validate(self, attrs):
        student = attrs.get("student", getattr(self.instance, "student", None))
        category = attrs.get("category", getattr(self.instance, "category", None))
        if student and category and student.school_id != category.school_id:
            raise serializers.ValidationError(
                "Category belongs to a different school than student."
            )
        return attrs


class PaymentSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student_fee.student.full_name", read_only=True)
    category_name = serializers.CharField(source="student_fee.category.name", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "student_fee",
            "student_name",
            "category_name",
            "amount",
            "method",
            "paid_at",
            "reference",
            "recorded_by",
            "note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "student_name",
            "category_name",
            "recorded_by",
            "created_at",
            "updated_at",
        ]

    def validate_amount(self, value):
        if value <= Decimal("0.00"):
            raise serializers.ValidationError("Payment amount must be greater than zero.")
        return value

    def create(self, validated_data):
        validated_data["recorded_by"] = self.context["request"].user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data["recorded_by"] = self.context["request"].user
        return super().update(instance, validated_data)
