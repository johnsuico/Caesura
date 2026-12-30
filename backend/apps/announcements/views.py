import logging

from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import IsDirectorOrAssistant
from apps.accounts.scoping import is_staff, visible_student_ids
from apps.students.models import Student

from .emailing import is_live_now, send_announcement_email
from .models import Announcement
from .serializers import AnnouncementSerializer

logger = logging.getLogger(__name__)


def visible_announcements(user, qs=None):
    """Announcement queryset scoped for ``user`` (D23).

    Staff see everything, including scheduled and expired posts; everyone
    else sees only live posts whose audience matches one of their students
    (parents: any linked child; students: themselves). Shared by
    ``AnnouncementViewSet`` and the dashboard so the rules live in one
    place. ``qs`` defaults to the standard select-related queryset."""
    if qs is None:
        qs = Announcement.objects.select_related("school", "author", "ensemble").all()
    if is_staff(user):
        return qs
    now = timezone.now()
    live = Q(published_at__isnull=True) | Q(published_at__lte=now)
    live &= Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    visible = visible_student_ids(user)
    if visible is None:
        # Defensive: staff were handled above.
        return qs.filter(live)
    if not visible:
        return qs.filter(live, audience_type=Announcement.Audience.ALL)
    students = list(
        Student.objects.filter(pk__in=visible).values_list(
            "grade", "section", "memberships__ensemble_id"
        )
    )
    grades = {str(g) for g, _s, _e in students}
    sections = {s for _g, s, _e in students if s}
    ensembles = {e for _g, _s, e in students if e}
    audience = Q(audience_type=Announcement.Audience.ALL)
    if grades:
        audience |= Q(audience_type=Announcement.Audience.GRADE, audience_target__in=grades)
    if sections:
        audience |= Q(audience_type=Announcement.Audience.SECTION, audience_target__in=sections)
    if ensembles:
        audience |= Q(audience_type=Announcement.Audience.ENSEMBLE, ensemble_id__in=ensembles)
    return qs.filter(live & audience)


class AnnouncementViewSet(viewsets.ModelViewSet):
    """Announcement feed. Staff see everything (including scheduled and
    expired posts); everyone else sees only posts whose audience matches
    one of their students (parents: any linked child; students: themselves).
    Posts are scheduled by ``published_at`` / ``expires_at`` and are never
    deleted from staff's view just because they expired."""

    queryset = Announcement.objects.select_related("school", "author", "ensemble").all()
    serializer_class = AnnouncementSerializer
    search_fields = ["title", "body"]
    filterset_fields = ["school", "audience_type", "is_pinned", "author"]
    ordering_fields = ["created_at", "published_at", "title"]
    ordering = ["-is_pinned", "-created_at", "-id"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        saved = serializer.save(author=self.request.user)
        # Email-on-create only when the post is already live (D29). Scheduled
        # posts go out with... nothing yet — there is no send worker. Email
        # failure must never fail the POST, so log and move on.
        if is_live_now(saved):
            try:
                send_announcement_email(saved)
            except Exception:
                logger.exception(
                    "Announcement %s created but email delivery failed", saved.pk
                )

    def get_queryset(self):
        return visible_announcements(self.request.user, super().get_queryset())
