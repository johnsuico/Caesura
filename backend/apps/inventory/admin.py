from django.contrib import admin

from .models import Checkout, EquipmentItem, RepairTicket


@admin.register(EquipmentItem)
class EquipmentItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "serial_number", "condition", "storage_location", "school", "is_active")
    list_filter = ("category", "condition", "school", "is_active")
    search_fields = ("name", "serial_number", "item_type", "storage_location")


@admin.register(Checkout)
class CheckoutAdmin(admin.ModelAdmin):
    list_display = ("equipment_item", "checked_out_to", "checked_out_by", "checked_out_at", "due_back", "returned_at", "is_overdue")
    list_filter = ("condition_out", "condition_in")
    search_fields = ("equipment_item__name", "checked_out_to__first_name", "checked_out_to__last_name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(RepairTicket)
class RepairTicketAdmin(admin.ModelAdmin):
    list_display = ("issue", "equipment_item", "status", "priority", "reported_by", "reported_at", "resolved_at")
    list_filter = ("status", "priority", "reported_at")
    search_fields = ("issue", "description", "equipment_item__name")
