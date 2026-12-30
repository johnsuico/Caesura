"""Music library (SPEC.md section 5.5, Phase 1B Slice 4).

Cataloging: ``MusicSelection`` (title, composer / arranger, grade level,
duration, publisher, storage location), its ``MusicPart`` rows
(instrument, copies, location), and ``Setlist`` / ``SetlistItem``
assignments to events. Since Phase 3 slice 2 (D28) a selection may also
carry a score ``pdf_file`` (PDF-only, 25 MB cap enforced in the
serializer); cataloging stays cataloging — no PDF parsing or indexing.
Setlist order is an explicit ``order`` field on the item, not a stored
position counter that would drift on insert/delete.
"""

from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models


class MusicSelection(models.Model):
    school = models.ForeignKey(
        "schools.School", on_delete=models.CASCADE, related_name="music_selections"
    )
    title = models.CharField(max_length=200)
    composer = models.CharField(max_length=120, blank=True)
    arranger = models.CharField(max_length=120, blank=True)
    grade_level = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Difficulty grade, e.g. 3.5.",
    )
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    publisher = models.CharField(max_length=150, blank=True)
    storage_location = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    pdf_file = models.FileField(
        upload_to="music_pdfs/%Y/%m/",
        blank=True,
        null=True,
        validators=[FileExtensionValidator(allowed_extensions=["pdf"])],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return f"{self.title}" if not self.composer else f"{self.title} - {self.composer}"


class MusicPart(models.Model):
    selection = models.ForeignKey(MusicSelection, on_delete=models.CASCADE, related_name="parts")
    instrument = models.CharField(max_length=80)
    copies = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    location = models.CharField(max_length=150, blank=True)
    notes = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["instrument"]
        constraints = [
            models.UniqueConstraint(
                fields=["selection", "instrument"], name="unique_part_per_selection_instrument"
            )
        ]

    def __str__(self):
        return f"{self.selection.title} - {self.instrument} x{self.copies}"


class Setlist(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="setlists")
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="setlists")
    title = models.CharField(max_length=200)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["event__starts_at", "title"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "title"], name="unique_setlist_per_event_title"
            )
        ]

    def __str__(self):
        return f"{self.event.title}: {self.title}"


class SetlistItem(models.Model):
    setlist = models.ForeignKey(Setlist, on_delete=models.CASCADE, related_name="items")
    selection = models.ForeignKey(
        MusicSelection, on_delete=models.PROTECT, related_name="setlist_items"
    )
    order = models.PositiveIntegerField(default=1)
    notes = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["setlist", "selection"], name="unique_selection_per_setlist"
            )
        ]

    def __str__(self):
        return f"{self.setlist.title} #{self.order}: {self.selection.title}"
