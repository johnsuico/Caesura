"""Phase 0 minimal Student record.

Deliberately bare-bones (name, grade, instrument, section, school) so the
Phase 1A inventory checkout has a person to attach to. Guardian contacts and
per-school-year ensemble membership arrive in Phase 1B (SPEC.md section 5.2).
"""

from django.conf import settings
from django.db import models


class Student(models.Model):
    class Grade(models.IntegerChoices):
        NINTH = 9, "9th"
        TENTH = 10, "10th"
        ELEVENTH = 11, "11th"
        TWELFTH = 12, "12th"

    INSTRUMENT_CHOICES = [
        ("Flute", "Flute"),
        ("Oboe", "Oboe"),
        ("Clarinet", "Clarinet"),
        ("Bass Clarinet", "Bass Clarinet"),
        ("Alto Saxophone", "Alto Saxophone"),
        ("Tenor Saxophone", "Tenor Saxophone"),
        ("Baritone Saxophone", "Baritone Saxophone"),
        ("Trumpet", "Trumpet"),
        ("French Horn", "French Horn"),
        ("Trombone", "Trombone"),
        ("Euphonium", "Euphonium"),
        ("Tuba", "Tuba"),
        ("Snare Drum", "Snare Drum"),
        ("Tenor Drum", "Tenor Drum"),
        ("Bass Drum", "Bass Drum"),
        ("Cymbals", "Cymbals"),
        ("Front Ensemble", "Front Ensemble"),
        ("Color Guard", "Color Guard"),
        ("Flag", "Flag"),
        ("Rifle", "Rifle"),
        ("Saber", "Saber"),
        ("Other", "Other"),
    ]

    SECTION_CHOICES = [
        ("Woodwinds", "Woodwinds"),
        ("Brass", "Brass"),
        ("Percussion", "Percussion"),
        ("Front Ensemble", "Front Ensemble"),
        ("Colorguard", "Colorguard"),
        ("Drumline", "Drumline"),
        ("Other", "Other"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_profile",
    )
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="students")
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    grade = models.PositiveSmallIntegerField(choices=Grade.choices)
    instrument = models.CharField(max_length=50, choices=INSTRUMENT_CHOICES)
    section = models.CharField(max_length=30, choices=SECTION_CHOICES)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.get_grade_display()}, {self.instrument})"
