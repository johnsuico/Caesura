"""Students and guardian contacts (SPEC.md section 5.2, Phase 1B Slice 1).

``Student.section`` remains the current snapshot used by fast filters and the
Phase 1A inventory screens; the authoritative per-school-year record is
``ensembles.StudentEnsemble`` (a new school year must not overwrite history).

Guardians are a many-to-many through ``StudentGuardian``: a contact may be
free-text only (name/email/phone) or linked to a parent ``User`` account,
which is what lets parent logins see their children's data (D13 / D17).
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
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=200, blank=True)
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_phone = models.CharField(max_length=30, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.get_grade_display()}, {self.instrument})"


class StudentGuardian(models.Model):
    """Guardian / parent contact for a student (many guardians per student).

    ``user`` is optional: free-text contacts have no login, while a linked
    parent account is how read scoping resolves "my children" (D17). A linked
    user may be the guardian for several students.
    """

    class Relationship(models.TextChoices):
        MOTHER = "mother", "Mother"
        FATHER = "father", "Father"
        GUARDIAN = "guardian", "Guardian"
        OTHER = "other", "Other"

    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="guardian_links"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="guardian_links",
    )
    name = models.CharField(max_length=150, help_text="Contact name when no user account is linked.")
    relationship = models.CharField(max_length=20, choices=Relationship.choices, default=Relationship.GUARDIAN)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_primary", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "user"],
                condition=models.Q(user__isnull=False),
                name="unique_guardian_user_per_student",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.get_relationship_display()}) for {self.student}"
