from django.contrib import admin

from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("last_name", "first_name", "grade", "instrument", "section", "school")
    list_filter = ("grade", "instrument", "section", "school", "is_active")
    search_fields = ("first_name", "last_name", "email")
