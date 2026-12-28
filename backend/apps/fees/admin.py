from django.contrib import admin

from .models import FeeCategory, Payment, StudentFee


@admin.register(FeeCategory)
class FeeCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "school", "is_active")
    list_filter = ("school", "is_active")
    search_fields = ("name",)


@admin.register(StudentFee)
class StudentFeeAdmin(admin.ModelAdmin):
    list_display = ("student", "category", "school_year", "amount", "due_date")
    list_filter = ("category", "school_year")
    search_fields = ("student__first_name", "student__last_name")
    autocomplete_fields = ("student", "category", "school_year")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("student_fee", "amount", "method", "paid_at", "recorded_by")
    list_filter = ("method", "paid_at")
    search_fields = (
        "student_fee__student__first_name",
        "student_fee__student__last_name",
        "reference",
    )
    autocomplete_fields = ("student_fee",)
