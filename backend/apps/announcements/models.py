"""Announcements (SPEC.md section 5.7, Phase 1B Slice 5).

In-app feed plus email-on-create (D29): when a post is created already
live, its audience's students and guardians get an email; scheduled posts
have no send worker yet. Audience is a single
``audience_type`` + optional ``audience_target`` pair, interpreted per
request against the caller's resolved student(s) in ``views.py``: ``all``
shows to everyone, ``grade`` matches ``Student.grade``, ``section`` matches
``Student.section`` (current snapshot, same as the attendance summary),
and ``ensemble`` matches current ``StudentEnsemble`` membership. Visibility
is computed, never stored, so a new school year or a new membership
changes what a user sees without touching announcement rows.
"""

from django.conf import settings
from django.db import models


class Announcement(models.Model):
    class Audience(models.TextChoices):
        ALL = "all", "All students"
        GRADE = "grade", "By grade"
        SECTION = "section", "By section"
        ENSEMBLE = "ensemble", "By ensemble"

    school = models.ForeignKey(
        "schools.School", on_delete=models.CASCADE, related_name="announcements"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="announcements",
        help_text="User who posted it; set from the request on create.",
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    audience_type = models.CharField(max_length=10, choices=Audience.choices, default=Audience.ALL)
    audience_target = models.CharField(
        max_length=60,
        blank=True,
        help_text="Grade number (e.g. '11'), section name (e.g. 'Brass'), "
        "or the id of an Ensemble. Blank for 'all'.",
    )
    ensemble = models.ForeignKey(
        "ensembles.Ensemble",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="announcements",
        help_text="Target ensemble when audience_type is 'ensemble'. "
        "Kept as a real FK so deleting an ensemble keeps the post "
        "visible to staff instead of silently retargeting it.",
    )
    is_pinned = models.BooleanField(default=False, help_text="Pin to the top of the feed.")
    published_at = models.DateTimeField(
        null=True, blank=True, help_text="When the post goes live. Blank means immediately."
    )
    expires_at = models.DateTimeField(
        null=True, blank=True, help_text="When the post stops showing. Blank means never."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_pinned", "-created_at", "-id"]

    def __str__(self):
        return f"{self.title} ({self.get_audience_type_display()})"
