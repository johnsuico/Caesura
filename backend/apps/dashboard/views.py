"""Dashboard aggregate (SPEC.md section 5.1, Phase 1B Slice 6).

Read-only composition of the existing apps' data — no models, no stored
state. Each section reuses that section's own read scoping (D24): events
are the shared schedule (D19), overdue checkouts and fees are filtered by
``visible_student_ids`` (D17 / D20), announcements go through
``announcements.visible_announcements`` (D23), and pending repairs are
equipment-wide, as in ``RepairTicketViewSet``. Serializers are the
sections' own, so a dashboard row renders exactly like its detail view.
"""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.scoping import visible_student_ids
from apps.announcements.serializers import AnnouncementSerializer
from apps.announcements.views import visible_announcements
from apps.events.models import Event
from apps.events.serializers import EventSerializer
from apps.fees.models import StudentFee
from apps.fees.serializers import StudentFeeSerializer
from apps.fees.views import annotate_paid
from apps.inventory.models import Checkout, RepairTicket
from apps.inventory.serializers import CheckoutSerializer, RepairTicketSerializer
from apps.schools.models import SchoolYear

TODAY_LIMIT = 20
UPCOMING_LIMIT = 5
OVERDUE_LIMIT = 10
REPAIR_LIMIT = 5
ANNOUNCEMENT_LIMIT = 5
OUTSTANDING_LIMIT = 5
ZERO = Decimal("0.00")


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        now = timezone.now()
        local_now = timezone.localtime(now)
        day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        visible = visible_student_ids(user)

        year = None
        if user.school_id:
            year = SchoolYear.current_for(user.school)
        if year is None:
            year = SchoolYear.objects.filter(is_current=True).first()
        school = user.school or (year.school if year else None)

        today_events = (
            Event.objects.select_related("ensemble", "school_year")
            .filter(starts_at__gte=day_start, starts_at__lt=day_end)
            .order_by("starts_at")[:TODAY_LIMIT]
        )
        upcoming_games = (
            Event.objects.select_related("ensemble", "school_year")
            .filter(
                starts_at__gte=day_end,
                event_type__in=[Event.Type.GAME, Event.Type.COMPETITION],
            )
            .order_by("starts_at")[:UPCOMING_LIMIT]
        )

        overdue_qs = (
            Checkout.objects.select_related(
                "equipment_item", "checked_out_to", "checked_out_by", "checked_in_by"
            )
            .filter(returned_at__isnull=True, due_back__lt=now)
            .order_by("due_back")
        )
        if visible is not None:
            overdue_qs = overdue_qs.filter(checked_out_to_id__in=visible)
        overdue_count = overdue_qs.count()

        repair_qs = (
            RepairTicket.objects.select_related("equipment_item", "reported_by")
            .filter(status__in=RepairTicket.OPEN_STATUSES)
            .order_by("-reported_at", "-id")
        )
        repair_count = repair_qs.count()

        return Response(
            {
                "school": {"id": school.pk, "name": school.name} if school else None,
                "school_year": (
                    {"id": year.pk, "label": year.label} if year else None
                ),
                "generated_at": now,
                "today": {
                    "date": day_start.date().isoformat(),
                    "events": EventSerializer(today_events, many=True).data,
                },
                "upcoming_games": EventSerializer(upcoming_games, many=True).data,
                "overdue_checkouts": {
                    "count": overdue_count,
                    "items": CheckoutSerializer(overdue_qs[:OVERDUE_LIMIT], many=True).data,
                },
                "pending_repairs": {
                    "count": repair_count,
                    "items": RepairTicketSerializer(repair_qs[:REPAIR_LIMIT], many=True).data,
                },
                "fees_outstanding": self._fees_outstanding(year, visible),
                "recent_announcements": AnnouncementSerializer(
                    visible_announcements(user)[:ANNOUNCEMENT_LIMIT], many=True
                ).data,
            }
        )

    def _fees_outstanding(self, year, visible):
        """Current-year fee totals and top balances, derived from payments.

        Returns None when the caller has no current school year. Balances
        and statuses come from the ``paid_amount`` annotation (as in
        ``StudentFeeViewSet``), so a payment recorded anywhere updates
        this view immediately."""
        if year is None:
            return None
        qs = annotate_paid(
            StudentFee.objects.select_related("student", "category", "school_year").filter(
                school_year_id=year.pk
            )
        )
        if visible is not None:
            qs = qs.filter(student_id__in=visible)
        fees = list(qs)
        assessed = sum((fee.amount for fee in fees), ZERO)
        paid = sum((fee.total_paid() for fee in fees), ZERO)
        by_status = {"paid": 0, "partial": 0, "unpaid": 0}
        for fee in fees:
            by_status[fee.fee_status] = by_status.get(fee.fee_status, 0) + 1
        outstanding = sorted(
            (fee for fee in fees if fee.balance > ZERO),
            key=lambda fee: fee.balance,
            reverse=True,
        )[:OUTSTANDING_LIMIT]
        return {
            "school_year": year.pk,
            "school_year_label": year.label,
            "totals": {
                "assessed": assessed,
                "paid": paid,
                "balance": assessed - paid,
                "fees": len(fees),
                "students": len({fee.student_id for fee in fees}),
            },
            "by_status": by_status,
            "outstanding": StudentFeeSerializer(outstanding, many=True).data,
        }
