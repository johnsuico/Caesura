"""Phase 1A inventory: EquipmentItem / Checkout / RepairTicket.

Inventory is category-agnostic (SPEC.md section 5.4 / section 8 decision 3):
instruments, uniforms, props, and pit equipment share one system because
the checkout / condition / due-back workflow is identical.

Checkouts are a transaction log (section 8 decision 1), not a
``current_holder`` field on the item. An item's availability is derived
from its open checkout / open repair ticket, so the log is the single
source of truth and history survives returns.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Condition(models.TextChoices):
    EXCELLENT = "excellent", "Excellent"
    GOOD = "good", "Good"
    FAIR = "fair", "Fair"
    POOR = "poor", "Poor"
    DAMAGED = "damaged", "Damaged"


class EquipmentItem(models.Model):
    class Category(models.TextChoices):
        INSTRUMENT = "instrument", "Instrument"
        UNIFORM = "uniform", "Uniform"
        PROP = "prop", "Prop"
        PIT_EQUIPMENT = "pit_equipment", "Pit Equipment"
        OTHER = "other", "Other"

    school = models.ForeignKey(
        "schools.School", on_delete=models.CASCADE, related_name="equipment_items"
    )
    name = models.CharField(max_length=200, help_text="e.g. 'Bach 37 Trumpet'.")
    category = models.CharField(max_length=20, choices=Category.choices)
    item_type = models.CharField(
        max_length=100, blank=True, help_text="e.g. 'Flute', 'Shako', 'Flag' — free text."
    )
    serial_number = models.CharField(max_length=100, blank=True)
    condition = models.CharField(max_length=20, choices=Condition.choices, default=Condition.GOOD)
    storage_location = models.CharField(max_length=100, blank=True, help_text="e.g. 'Band Room, Cabinet 3'.")
    value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "serial_number"],
                condition=Q(serial_number__gt=""),
                name="unique_serial_per_school",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"

    @property
    def active_checkout(self):
        """The open Checkout for this item, or None."""
        return self.checkouts.filter(returned_at__isnull=True).first()

    @property
    def has_open_repair_ticket(self):
        return self.repair_tickets.filter(status__in=RepairTicket.OPEN_STATUSES).exists()

    @property
    def is_available(self):
        return self.is_active and self.active_checkout is None and not self.has_open_repair_ticket

    @property
    def is_overdue(self):
        checkout = self.active_checkout
        return bool(
            checkout and checkout.due_back and checkout.due_back < timezone.now()
        )

    @property
    def current_status(self):
        """Derived, never stored: checked_out / overdue / in_repair / unavailable / available."""
        if self.is_overdue:
            return "overdue"
        if self.active_checkout is not None:
            return "checked_out"
        if self.has_open_repair_ticket:
            return "in_repair"
        if not self.is_active:
            return "unavailable"
        return "available"


class Checkout(models.Model):
    """One checkout/return transaction. Open while ``returned_at`` is NULL."""

    equipment_item = models.ForeignKey(
        EquipmentItem, on_delete=models.CASCADE, related_name="checkouts"
    )
    checked_out_to = models.ForeignKey(
        "students.Student", on_delete=models.CASCADE, related_name="checkouts"
    )
    checked_out_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="checkouts_issued",
    )
    checked_out_at = models.DateTimeField(default=timezone.now)
    due_back = models.DateTimeField(null=True, blank=True)
    returned_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="checkouts_returned",
    )
    condition_out = models.CharField(max_length=20, choices=Condition.choices, default=Condition.GOOD)
    condition_in = models.CharField(max_length=20, choices=Condition.choices, null=True, blank=True)
    notes = models.TextField(blank=True, help_text="Notes recorded at checkout.")
    return_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-checked_out_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["equipment_item"],
                condition=Q(returned_at__isnull=True),
                name="unique_open_checkout_per_item",
            )
        ]

    def __str__(self):
        return f"{self.equipment_item} -> {self.checked_out_to} ({self.checked_out_at:%Y-%m-%d})"

    @property
    def is_open(self):
        return self.returned_at is None

    @property
    def is_overdue(self):
        return bool(self.is_open and self.due_back and self.due_back < timezone.now())

    def mark_returned(self, *, checked_in_by, condition_in=None, return_notes=""):
        self.returned_at = timezone.now()
        self.checked_in_by = checked_in_by
        if condition_in:
            self.condition_in = condition_in
        if return_notes:
            self.return_notes = return_notes
        self.save(update_fields=["returned_at", "checked_in_by", "condition_in", "return_notes", "updated_at"])


class RepairTicket(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In Progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    OPEN_STATUSES = (Status.OPEN, Status.IN_PROGRESS)

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    equipment_item = models.ForeignKey(
        EquipmentItem, on_delete=models.CASCADE, related_name="repair_tickets"
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="repair_tickets_reported",
    )
    issue = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.NORMAL)
    cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    reported_at = models.DateTimeField(default=timezone.now)
    expected_return_date = models.DateField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reported_at"]

    def __str__(self):
        return f"{self.issue} — {self.equipment_item} ({self.get_status_display()})"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    def save(self, *args, **kwargs):
        previous = None
        if self.pk:
            previous = RepairTicket.objects.filter(pk=self.pk).values_list("status", flat=True).first()
        if self.status in (self.Status.RESOLVED, self.Status.CLOSED):
            if previous not in (self.Status.RESOLVED, self.Status.CLOSED):
                self.resolved_at = timezone.now()
        elif self.status in self.OPEN_STATUSES:
            self.resolved_at = None
        super().save(*args, **kwargs)

