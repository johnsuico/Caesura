"""Fees (SPEC.md section 5.6, Phase 1B Slice 3).

``StudentFee`` is an assessment (what a student owes for a category in a
school year). ``Payment`` is an append-only transaction log of manual
recordings (cash, check, card...). Paid amount, balance, and the
Paid/Partial/Unpaid status are *derived* from the payment log on demand
(cf. D10-D12) - there is no stored status or running total to drift.
"""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

ZERO = Decimal("0.00")


class FeeCategory(models.Model):
    school = models.ForeignKey(
        "schools.School", on_delete=models.CASCADE, related_name="fee_categories"
    )
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"], name="unique_fee_category_per_school"
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.school})"


class StudentFee(models.Model):
    student = models.ForeignKey(
        "students.Student", on_delete=models.CASCADE, related_name="student_fees"
    )
    category = models.ForeignKey(FeeCategory, on_delete=models.PROTECT, related_name="student_fees")
    school_year = models.ForeignKey(
        "schools.SchoolYear", on_delete=models.CASCADE, related_name="student_fees"
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))]
    )
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["due_date", "student__last_name", "student__first_name"]

    def __str__(self):
        return f"{self.student} - {self.category} ${self.amount:.2f}"

    def total_paid(self):
        """Sum of recorded payments; uses the ``paid_amount`` annotation
        when the queryset provides it, otherwise aggregates on demand."""
        annotated = getattr(self, "paid_amount", None)
        if annotated is not None:
            return annotated
        total = self.payments.aggregate(total=Sum("amount"))["total"]
        return total if total is not None else ZERO

    @property
    def balance(self):
        return self.amount - self.total_paid()

    @property
    def fee_status(self):
        """Derived Paid / Partial / Unpaid - never stored."""
        paid = self.total_paid()
        if paid >= self.amount:
            return "paid"
        if paid > ZERO:
            return "partial"
        return "unpaid"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        CHECK = "check", "Check"
        CARD = "card", "Card"
        OTHER = "other", "Other"

    student_fee = models.ForeignKey(StudentFee, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.CASH)
    paid_at = models.DateField(default=timezone.localdate)
    reference = models.CharField(
        max_length=100, blank=True, help_text="Check number, receipt id, etc."
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments_recorded",
    )
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["paid_at", "id"]

    def __str__(self):
        return f"{self.student_fee} - ${self.amount:.2f} ({self.get_method_display()})"
