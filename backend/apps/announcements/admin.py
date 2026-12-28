from django.contrib import admin

from .models import Announcement


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "school",
        "audience_type",
        "audience_target",
        "is_pinned",
        "published_at",
        "created_at",
    )
    list_filter = ("school", "audience_type", "is_pinned", "author")
    search_fields = ("title", "body")
    ordering = ("-is_pinned", "-created_at")
    date_hierarchy = "created_at"
