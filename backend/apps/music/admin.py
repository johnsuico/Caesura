from django.contrib import admin

from .models import MusicPart, MusicSelection, Setlist, SetlistItem


class MusicPartInline(admin.TabularInline):
    model = MusicPart
    extra = 0


@admin.register(MusicSelection)
class MusicSelectionAdmin(admin.ModelAdmin):
    list_display = ("title", "composer", "grade_level", "publisher", "storage_location")
    list_filter = ("school", "grade_level")
    search_fields = ("title", "composer", "arranger", "publisher")
    inlines = [MusicPartInline]


@admin.register(MusicPart)
class MusicPartAdmin(admin.ModelAdmin):
    list_display = ("selection", "instrument", "copies", "location")
    list_filter = ("instrument",)
    search_fields = ("selection__title", "instrument")
    autocomplete_fields = ("selection",)


class SetlistItemInline(admin.TabularInline):
    model = SetlistItem
    extra = 0
    autocomplete_fields = ("selection",)


@admin.register(Setlist)
class SetlistAdmin(admin.ModelAdmin):
    list_display = ("title", "event", "school")
    list_filter = ("school", "event__school_year")
    search_fields = ("title", "event__title")
    inlines = [SetlistItemInline]


@admin.register(SetlistItem)
class SetlistItemAdmin(admin.ModelAdmin):
    list_display = ("setlist", "order", "selection")
    list_filter = ("setlist__event",)
    autocomplete_fields = ("setlist", "selection")
