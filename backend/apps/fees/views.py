from decimal import Decimal

from django.db.models import Count, DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsDirectorOrAssistant
from apps.accounts.scoping import visible_student_ids

from .models import FeeCategory, Payment, StudentFee
from .serializers import FeeCategorySerializer, PaymentSerializer, StudentFeeSerializer

ZERO = Decimal("0.00")


ZERO_VALUE = Value(ZERO, output_field=DecimalField(max_digits=10, decimal_places=2))


def annotate_paid(qs):
    return qs.annotate(paid_amount=Coalesce(Sum("payments__amount"), ZERO_VALUE))


class FeeCategoryViewSet(viewsets.ModelViewSet):
    queryset = FeeCategory.objects.all()
    serializer_class = FeeCategorySerializer
    filterset_fields = ["school", "is_active"]
    search_fields = ["name", "description"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]


class StudentFeeViewSet(viewsets.ModelViewSet):
    serializer_class = StudentFeeSerializer
    filterset_fields = ["student", "category", "school_year"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = annotate_paid(
            StudentFee.objects.select_related("student", "category", "school_year").all()
        )
        visible = visible_student_ids(self.request.user)
        if visible is None:
            pass
        elif not visible:
            return qs.none()
        else:
            qs = qs.filter(student_id__in=visible)
        status_filter = self.request.query_params.get("status")
        if status_filter == "unpaid":
            qs = qs.filter(paid_amount=ZERO)
        elif status_filter == "partial":
            qs = qs.filter(paid_amount__gt=ZERO, paid_amount__lt=F("amount"))
        elif status_filter == "paid":
            qs = qs.filter(paid_amount__gte=F("amount"))
        return qs

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        """Per-student fee totals for a school year, derived from payments.

        Query params: school_year (required), category (optional).
        Non-staff callers only ever see their own scoped students.
        """
        school_year = request.query_params.get("school_year")
        if not school_year:
            return Response({"detail": "school_year query param is required."}, status=400)
        qs = StudentFee.objects.filter(school_year_id=school_year)
        visible = visible_student_ids(request.user)
        if visible is None:
            pass
        elif not visible:
            qs = qs.none()
        else:
            qs = qs.filter(student_id__in=visible)
        category = request.query_params.get("category")
        if category:
            qs = qs.filter(category_id=category)
        # Aggregate assessed and paid separately: joining payments into the
        # fee query would multiply assessed amounts per payment row.
        assessed_rows = qs.values("student_id").annotate(
            assessed=Coalesce(Sum("amount"), ZERO_VALUE),
            fee_count=Count("id"),
        )
        paid_qs = Payment.objects.filter(student_fee__school_year_id=school_year)
        if visible is not None and visible:
            paid_qs = paid_qs.filter(student_fee__student_id__in=visible)
        elif visible is not None:
            paid_qs = paid_qs.none()
        if category:
            paid_qs = paid_qs.filter(student_fee__category_id=category)
        paid_by_student = {
            row["student_fee__student_id"]: Decimal(str(row["paid"]))
            for row in paid_qs.values("student_fee__student_id").annotate(
                paid=Coalesce(Sum("amount"), ZERO_VALUE)
            )
        }
        from apps.students.models import Student

        student_map = {
            s.pk: s
            for s in Student.objects.filter(
                pk__in=[row["student_id"] for row in assessed_rows]
            ).only("id", "first_name", "last_name", "grade", "section")
        }
        by_student = []
        totals = {"assessed": ZERO, "paid": ZERO, "balance": ZERO, "fees": 0, "students": 0}
        for row in assessed_rows:
            student = student_map.get(row["student_id"])
            if student is None:
                continue
            assessed = Decimal(str(row["assessed"]))
            paid = paid_by_student.get(row["student_id"], ZERO)
            balance = assessed - paid
            if paid >= assessed:
                fee_status = "paid"
            elif paid > ZERO:
                fee_status = "partial"
            else:
                fee_status = "unpaid"
            by_student.append(
                {
                    "student": row["student_id"],
                    "full_name": f"{student.first_name} {student.last_name}",
                    "grade": student.grade,
                    "section": student.section,
                    "assessed": assessed,
                    "paid": paid,
                    "balance": balance,
                    "fee_count": row["fee_count"],
                    "status": fee_status,
                }
            )
            totals["assessed"] += assessed
            totals["paid"] += paid
            totals["balance"] += balance
            totals["fees"] += row["fee_count"]
            totals["students"] += 1
        by_student.sort(key=lambda r: r["full_name"])
        return Response(
            {
                "school_year": int(school_year),
                "category": category or None,
                "by_student": by_student,
                "totals": totals,
            }
        )


class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.select_related(
        "student_fee__student", "student_fee__category", "recorded_by"
    ).all()
    serializer_class = PaymentSerializer
    filterset_fields = ["student_fee", "method", "recorded_by"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsDirectorOrAssistant()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        visible = visible_student_ids(self.request.user)
        if visible is None:
            return qs
        if not visible:
            return qs.none()
        return qs.filter(student_fee__student_id__in=visible)
