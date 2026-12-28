"""Events and attendance (SPEC.md section 5.3, Phase 1B Slice 2).

Attendance is a fact table, not stored state on the student or event:
``AttendanceRecord`` is one row per (event, student). Season summaries are
aggregated from these rows on demand, so a corrected mark or a new school
year never needs a recompute job or a stored counter (cf. D10-D12).
"""

from django.conf import settings
from django.db import models


class Event(models.Model):
    class Type(models.TextChoices):
        REHEARSAL = "rehearsal", "Rehearsal"
        GAME = "game", "Game"
        COMPETITION = "competition", "Competition"
        TRAVEL = "travel", "Travel"
        OTHER = "other", "Other"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="events")
    school_year = models.ForeignKey(
        "schools.SchoolYear", on_delete=models.CASCADE, related_name="events"
    )
    ensemble = models.ForeignKey(
        "ensembles.Ensemble",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
        help_text="Ensemble this event is for; blank means all ensembles.",
    )
    title = models.CharField(max_length=200)
    event_type = models.CharField(max_length=20, choices=Type.choices, default=Type.REHEARSAL)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    call_time = models.DateTimeField(
        null=True, blank=True, help_text="When students must arrive (before starts_at)."
    )
    location = models.CharField(max_length=200, blank=True)
    requires_uniform = models.BooleanField(default=False)
    travel_notes = models.TextField(blank=True, help_text="Bus, departure, chaperone notes.")
    notes = models.TextField(blank=True, help_text="Notes for students.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["starts_at"]
        indexes = [models.Index(fields=["school", "starts_at"])]

    def __str__(self):
        return f"{self.title} ({self.get_event_type_display()}, {self.starts_at:%Y-%m-%d %H:%M})"


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        TARDY = "tardy", "Tardy"
        EXCUSED = "excused", "Excused"
        ABSENT = "absent", "Absent"
        NO_CALL = "no_call", "No Call"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="attendance_records")
    student = models.ForeignKey(
        "students.Student", on_delete=models.CASCADE, related_name="attendance_records"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PRESENT)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_records_recorded",
    )
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["student__last_name", "student__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "student"], name="unique_attendance_per_event_student"
            )
        ]

    def __str__(self):
        return f"{self.student} \u2014 {self.event.title}: {self.get_status_display()}"
