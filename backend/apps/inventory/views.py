from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsDirectorOrAssistant

from .models import Checkout, EquipmentItem, RepairTicket
from .serializers import (
    CheckoutSerializer,
    EquipmentItemSerializer,
    RepairTicketSerializer,
    ReturnCheckoutSerializer,
)


def _is_staff(user):
    return bool(user and user.is_authenticated and user.is_assistant_or_above)


class EquipmentItemViewSet(viewsets.ModelViewSet):
    queryset = EquipmentItem.objects.select_related("school").all()
    serializer_class = EquipmentItemSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        for param in ("school", "category", "condition", "storage_location", "is_active"):
            value = self.request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(serial_number__icontains=search)
                | Q(item_type__icontains=search)
            )
        status_filter = self.request.query_params.get("status")
        if status_filter:
            open_checkout = Checkout.objects.filter(
                equipment_item=OuterRef("pk"), returned_at__isnull=True
            )
            open_repair = RepairTicket.objects.filter(
                equipment_item=OuterRef("pk"), status__in=RepairTicket.OPEN_STATUSES
            )
            qs = qs.annotate(
                _has_open_checkout=Exists(open_checkout),
                _has_open_repair=Exists(open_repair),
                _is_overdue=Exists(
                    open_checkout.filter(due_back__lt=timezone.now())
                ),
            )
            if status_filter == "available":
                qs = qs.filter(
                    is_active=True, _has_open_checkout=False, _has_open_repair=False
                )
            elif status_filter == "checked_out":
                qs = qs.filter(_has_open_checkout=True, _is_overdue=False)
            elif status_filter == "overdue":
                qs = qs.filter(_is_overdue=True)
            elif status_filter == "in_repair":
                qs = qs.filter(_has_open_repair=True)
            elif status_filter == "unavailable":
                qs = qs.filter(is_active=False)
        return qs


class CheckoutViewSet(viewsets.ModelViewSet):
    """Transaction log: list/retrieve/create + ``return`` action only.

    Updates and deletes are disabled (``http_method_names``) — history is
    immutable except for recording a return, which closes the open row.
    """

    queryset = (
        Checkout.objects.select_related(
            "equipment_item", "checked_out_to", "checked_out_by", "checked_in_by"
        ).all()
    )
    serializer_class = CheckoutSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.action in ("create", "return_checkout"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_authenticated and user.role == user.Role.STUDENT:
            # Students only ever see their own checkouts (cf. students view).
            if hasattr(user, "student_profile"):
                qs = qs.filter(checked_out_to=user.student_profile)
            else:
                qs = qs.none()
        elif user.is_authenticated and user.role == user.Role.PARENT:
            # No guardian->student link exists yet (Phase 1B), so parents
            # cannot be scoped to a child; they see no checkouts for now.
            qs = qs.none()
        for param in ("equipment_item", "checked_out_to", "school"):
            value = self.request.query_params.get(param)
            if value:
                if param == "school":
                    qs = qs.filter(equipment_item__school_id=value)
                else:
                    qs = qs.filter(**{param: value})
        open_param = self.request.query_params.get("is_open")
        if open_param is not None:
            qs = qs.filter(returned_at__isnull=(open_param.lower() == "true"))
        if self.request.query_params.get("overdue") == "true":
            qs = qs.filter(returned_at__isnull=True, due_back__lt=timezone.now())
        return qs

    @action(detail=True, methods=["post"], url_path="return")
    def return_checkout(self, request, pk=None):
        checkout = self.get_object()
        if not checkout.is_open:
            return Response(
                {"detail": "This checkout has already been returned."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = ReturnCheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        checkout.mark_returned(
            checked_in_by=request.user,
            condition_in=serializer.validated_data.get("condition_in"),
            return_notes=serializer.validated_data.get("return_notes", ""),
        )
        return Response(CheckoutSerializer(checkout).data)


class RepairTicketViewSet(viewsets.ModelViewSet):
    queryset = (
        RepairTicket.objects.select_related("equipment_item", "reported_by").all()
    )
    serializer_class = RepairTicketSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        for param in ("equipment_item", "status", "priority"):
            value = self.request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        school = self.request.query_params.get("school")
        if school:
            qs = qs.filter(equipment_item__school_id=school)
        open_param = self.request.query_params.get("is_open")
        if open_param is not None:
            qs = qs.filter(status__in=RepairTicket.OPEN_STATUSES) if open_param.lower() == "true" else qs.exclude(
                status__in=RepairTicket.OPEN_STATUSES
            )
        return qs
