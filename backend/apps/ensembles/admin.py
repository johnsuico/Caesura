from django.contrib import admin

from .models import Ensemble, Section, StudentEnsemble


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("name", "school", "is_active")
    list_filter = ("school", "is_active")
    search_fields = ("name",)


@admin.register(Ensemble)
class EnsembleAdmin(admin.ModelAdmin):
    list_display = ("name", "school", "section", "is_active")
    list_filter = ("school", "section", "is_active")
    search_fields = ("name",)


@admin.register(StudentEnsemble)
class StudentEnsembleAdmin(admin.ModelAdmin):
    list_display = ("student", "ensemble", "school_year", "section", "role", "is_active")
    list_filter = ("ensemble", "school_year", "section", "role", "is_active")
    search_fields = ("student__first_name", "student__last_name")
