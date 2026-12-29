from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "school",
        "is_staff",
        "is_active",
    )
    list_filter = ("role", "is_staff", "is_active", "school")
    search_fields = ("username", "email", "first_name", "last_name")
    fieldsets = BaseUserAdmin.fieldsets + (("Caesura Core", {"fields": ("role", "school", "phone")}),)
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Caesura Core", {"fields": ("role", "school", "phone")}),
    )
