"""Ensembles, sections, and per-school-year membership (SPEC.md 5.2).

Membership is keyed by (student, ensemble, school_year): starting a new
school year adds rows, it never overwrites last year's history (SPEC 8).
``StudentEnsemble.section`` is the student's section for that ensemble and
year (e.g. Woodwinds for the Marching Band); it may be blank.
"""

from django.db import models


class Section(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="sections")
    name = models.CharField(max_length=60, help_text="e.g. Woodwinds, Brass, Drumline")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="unique_section_per_school")
        ]

    def __str__(self):
        return f"{self.name} ({self.school})"


class Ensemble(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="ensembles")
    name = models.CharField(max_length=100, help_text="e.g. Marching Band, Concert Band")
    section = models.ForeignKey(
        Section,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ensembles",
        help_text="Primary section, if this ensemble is section-specific.",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="unique_ensemble_per_school")
        ]

    def __str__(self):
        return f"{self.name} ({self.school})"


class StudentEnsemble(models.Model):
    class Role(models.TextChoices):
        MEMBER = "member", "Member"
        SECTION_LEADER = "section_leader", "Section Leader"
        CAPTAIN = "captain", "Captain"

    student = models.ForeignKey(
        "students.Student", on_delete=models.CASCADE, related_name="memberships"
    )
    ensemble = models.ForeignKey(Ensemble, on_delete=models.CASCADE, related_name="memberships")
    school_year = models.ForeignKey(
        "schools.SchoolYear", on_delete=models.CASCADE, related_name="memberships"
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="memberships",
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-school_year__start_year", "ensemble__name", "student__last_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "ensemble", "school_year"],
                name="unique_membership_per_year",
            )
        ]

    def __str__(self):
        return f"{self.student} in {self.ensemble} ({self.school_year.label})"
