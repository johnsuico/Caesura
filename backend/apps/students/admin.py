from django.contrib import admin

from .models import Student, StudentGuardian


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("last_name", "first_name", "grade", "instrument", "section", "school")
    list_filter = ("grade", "instrument", "section", "school", "is_active")
    search_fields = ("first_name", "last_name", "email")


@admin.register(StudentGuardian)
class StudentGuardianAdmin(admin.ModelAdmin):
    list_display = ("name", "student", "relationship", "user", "is_primary")
    list_filter = ("relationship", "is_primary")
    search_fields = ("name", "email", "phone", "student__first_name", "student__last_name")
