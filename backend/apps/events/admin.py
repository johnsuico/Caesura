from django.contrib import admin

from .models import AttendanceRecord, Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "event_type", "school_year", "starts_at", "call_time", "ensemble")
    list_filter = ("event_type", "school", "school_year", "requires_uniform")
    search_fields = ("title", "location")


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("event", "student", "status", "recorded_by", "updated_at")
    list_filter = ("status", "event__school_year")
    search_fields = ("student__first_name", "student__last_name", "event__title")
    autocomplete_fields = ("event", "student")
