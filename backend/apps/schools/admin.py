from django.contrib import admin

from .models import School, SchoolYear


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "short_name", "city", "state")
    search_fields = ("name", "short_name", "city")


@admin.register(SchoolYear)
class SchoolYearAdmin(admin.ModelAdmin):
    list_display = ("school", "label", "is_current", "start_date", "end_date")
    list_filter = ("is_current", "school")
    search_fields = ("school__name", "school__short_name")
