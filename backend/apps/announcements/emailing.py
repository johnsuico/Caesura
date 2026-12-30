"""Announcement email delivery (D29).

Emails are sent only on create, and only when the post is live at creation
time (not scheduled for later, not already expired). Recipients are the
students matching the announcement's audience within the announcement's
school, plus every linked ``StudentGuardian`` email — guardians are the real
recipients for minors, and student addresses are optional on the model.
Matching mirrors ``views.visible_announcements`` (audience computed per
post, never stored); the in-app feed remains the source of truth and this
module is a best-effort notification on top. Delivery failures are logged
by the caller and must never fail the create request.
"""

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from apps.ensembles.models import StudentEnsemble
from apps.students.models import Student, StudentGuardian

from .models import Announcement

logger = logging.getLogger(__name__)


def is_live_now(announcement):
    """True when ``announcement`` is within its published/expires window
    right now (blank ``published_at`` means immediately live)."""
    now = timezone.now()
    if announcement.published_at is not None and announcement.published_at > now:
        return False
    if announcement.expires_at is not None and announcement.expires_at <= now:
        return False
    return True


def _audience_label(announcement):
    """Human summary of the audience, matching the API's ``audience_label``."""
    if announcement.audience_type == Announcement.Audience.ALL:
        return "All students"
    if announcement.audience_type == Announcement.Audience.ENSEMBLE:
        return (
            f"Ensemble: {announcement.ensemble.name}"
            if announcement.ensemble_id
            else "Ensemble (deleted)"
        )
    return f"{announcement.get_audience_type_display()}: {announcement.audience_target or '?'}"


def audience_recipient_emails(announcement):
    """Distinct, non-blank, lowercased email addresses for the announcement's
    audience within its school.

    Students are matched by ``audience_type`` (``all``, ``grade`` via
    ``Student.grade``, ``section`` via ``Student.section``, ``ensemble`` via
    ``StudentEnsemble`` membership for ``announcement.ensemble`` — any school
    year, matching ``visible_announcements``). Then every linked guardian's
    email is added too, deduped, blanks dropped, sorted.
    """
    students = Student.objects.filter(school_id=announcement.school_id)
    if announcement.audience_type == Announcement.Audience.GRADE:
        try:
            grade = int(announcement.audience_target)
        except (TypeError, ValueError):
            return []
        students = students.filter(grade=grade)
    elif announcement.audience_type == Announcement.Audience.SECTION:
        students = students.filter(section=announcement.audience_target)
    elif announcement.audience_type == Announcement.Audience.ENSEMBLE:
        if announcement.ensemble_id is None:
            return []
        student_ids = StudentEnsemble.objects.filter(
            ensemble_id=announcement.ensemble_id
        ).values_list("student_id", flat=True)
        students = students.filter(pk__in=student_ids)
    # audience_type == "all": no extra filter.

    student_emails = {
        email.strip().lower()
        for email in students.values_list("email", flat=True)
        if email and email.strip()
    }
    # Guardians are the real email recipients for minors: add the guardian
    # emails of the matched students (all students when audience is "all").
    if announcement.audience_type == Announcement.Audience.ALL:
        guardian_qs = StudentGuardian.objects.filter(
            student__school_id=announcement.school_id
        )
    else:
        guardian_qs = StudentGuardian.objects.filter(
            student__in=students
        )
    guardian_emails = {
        email.strip().lower()
        for email in guardian_qs.values_list("email", flat=True)
        if email and email.strip()
    }
    return sorted(student_emails | guardian_emails)


def send_announcement_email(announcement):
    """Send one email to every recipient of ``announcement``.

    Returns the number of recipients emailed (0 when there are none, in
    which case nothing is sent). Raises on delivery failure; callers decide
    how to handle that (the view logs and moves on, D29).
    """
    recipients = audience_recipient_emails(announcement)
    if not recipients:
        return 0
    message = EmailMultiAlternatives(
        subject=f"[{announcement.school.name}] {announcement.title}",
        body=(
            f"{announcement.title}\n"
            f"{'=' * len(announcement.title)}\n\n"
            f"{announcement.body}\n\n"
            f"Audience: {_audience_label(announcement)}\n"
            f"School: {announcement.school.name}\n"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=recipients,
    )
    message.send(fail_silently=False)
    return len(recipients)