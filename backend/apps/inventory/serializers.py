from django.utils import timezone
from rest_framework import serializers

from .models import Checkout, Condition, EquipmentItem, RepairTicket


class CheckoutSerializer(serializers.ModelSerializer):
    student_full_name = serializers.SerializerMethodField(read_only=True)
    equipment_name = serializers.CharField(source="equipment_item.name", read_only=True)
    equipment_category = serializers.CharField(source="equipment_item.category", read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    checked_out_by_name = serializers.SerializerMethodField(read_only=True)
    checked_in_by_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Checkout
        fields = [
            "id",
            "equipment_item",
            "equipment_name",
            "equipment_category",
            "checked_out_to",
            "student_full_name",
            "checked_out_by",
            "checked_out_by_name",
            "checked_out_at",
            "due_back",
            "returned_at",
            "checked_in_by",
            "checked_in_by_name",
            "condition_out",
            "condition_in",
            "notes",
            "return_notes",
            "is_open",
            "is_overdue",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "checked_out_by",
            "returned_at",
            "checked_in_by",
            "condition_in",
            "return_notes",
            "is_open",
            "is_overdue",
            "created_at",
            "updated_at",
        ]

    def get_student_full_name(self, obj):
        return f"{obj.checked_out_to.first_name} {obj.checked_out_to.last_name}".strip()

    def get_checked_out_by_name(self, obj):
        return obj.checked_out_by.get_full_name() or obj.checked_out_by.username

    def get_checked_in_by_name(self, obj):
        if obj.checked_in_by is None:
            return None
        return obj.checked_in_by.get_full_name() or obj.checked_in_by.username

    def validate(self, attrs):
        item = attrs.get("equipment_item")
        student = attrs.get("checked_out_to")
        if item is None or student is None:
            return attrs
        if item.school_id != student.school_id:
            raise serializers.ValidationError(
                "Student and equipment item must belong to the same school."
            )
        if not item.is_active:
            raise serializers.ValidationError("Inactive equipment cannot be checked out.")
        if item.active_checkout is not None:
            raise serializers.ValidationError(
                "This item already has an open checkout. Return it before checking it out again."
            )
        if item.has_open_repair_ticket:
            raise serializers.ValidationError(
                "This item has an open repair ticket and cannot be checked out."
            )
        due_back = attrs.get("due_back")
        checked_out_at = attrs.get("checked_out_at") or timezone.now()
        if due_back and due_back < checked_out_at:
            raise serializers.ValidationError("due_back cannot be before checked_out_at.")
        return attrs

    def create(self, validated_data):
        validated_data["checked_out_by"] = self.context["request"].user
        return super().create(validated_data)


class ReturnCheckoutSerializer(serializers.Serializer):
    condition_in = serializers.ChoiceField(choices=Condition.choices, required=False)
    return_notes = serializers.CharField(required=False, allow_blank=True, default="")


class EquipmentItemSerializer(serializers.ModelSerializer):
    current_status = serializers.ReadOnlyField()
    is_available = serializers.BooleanField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    active_checkout = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = EquipmentItem
        fields = [
            "id",
            "school",
            "name",
            "category",
            "item_type",
            "serial_number",
            "condition",
            "storage_location",
            "value",
            "notes",
            "is_active",
            "current_status",
            "is_available",
            "is_overdue",
            "active_checkout",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "current_status", "is_available", "is_overdue", "active_checkout", "created_at", "updated_at"]

    def get_active_checkout(self, obj):
        checkout = obj.active_checkout
        return CheckoutSerializer(checkout).data if checkout is not None else None


class RepairTicketSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment_item.name", read_only=True)
    reported_by_name = serializers.SerializerMethodField(read_only=True)
    is_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = RepairTicket
        fields = [
            "id",
            "equipment_item",
            "equipment_name",
            "reported_by",
            "reported_by_name",
            "issue",
            "description",
            "status",
            "priority",
            "cost",
            "reported_at",
            "expected_return_date",
            "resolved_at",
            "is_open",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "reported_by", "resolved_at", "is_open", "created_at", "updated_at"]

    def get_reported_by_name(self, obj):
        if obj.reported_by is None:
            return None
        return obj.reported_by.get_full_name() or obj.reported_by.username

    def create(self, validated_data):
        validated_data["reported_by"] = self.context["request"].user
        return super().create(validated_data)
