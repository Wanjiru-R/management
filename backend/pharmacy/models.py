from django.db import models

# Create your models here.
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.models import BaseModel


class Drug(BaseModel):
    class Form(models.TextChoices):
        TABLET = "tablet", "Tablet"
        CAPSULE = "capsule", "Capsule"
        SYRUP = "syrup", "Syrup / Suspension"
        INJECTION = "injection", "Injection"
        CREAM = "cream", "Cream / Ointment"
        DROPS = "drops", "Drops"
        INHALER = "inhaler", "Inhaler"
        OTHER = "other", "Other"

    generic_name = models.CharField(max_length=150, db_index=True)
    brand_name = models.CharField(max_length=150, blank=True)
    strength = models.CharField(max_length=50, blank=True)       # e.g. "500mg"
    form = models.CharField(max_length=10, choices=Form.choices, default=Form.TABLET)
    dispensing_unit = models.CharField(max_length=20, default="tablet")  # tablet, ml, vial...
    category = models.CharField(max_length=100, blank=True)      # e.g. Antibiotic
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)   # KSh per unit
    reorder_level = models.PositiveIntegerField(default=20)
    prescription_only = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["generic_name", "strength"]
        constraints = [
            models.UniqueConstraint(
                fields=["generic_name", "strength", "form"],
                condition=Q(deleted_at__isnull=True),
                name="unique_active_drug",
            )
        ]

    def __str__(self):
        return f"{self.generic_name} {self.strength} ({self.get_form_display()})".strip()

    @property
    def stock_quantity(self):
        """Usable stock = unexpired batches only."""
        return (
            self.batches.filter(expiry_date__gt=timezone.localdate())
            .aggregate(total=Coalesce(Sum("quantity_remaining"), 0))["total"]
        )


class StockBatch(BaseModel):
    drug = models.ForeignKey(Drug, on_delete=models.PROTECT, related_name="batches")
    batch_number = models.CharField(max_length=50)
    expiry_date = models.DateField(db_index=True)
    quantity_received = models.PositiveIntegerField()
    quantity_remaining = models.PositiveIntegerField()
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    supplier = models.CharField(max_length=150, blank=True)
    received_at = models.DateTimeField(default=timezone.now)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="received_batches",
    )

    class Meta:
        ordering = ["expiry_date", "created_at"]   # first-expiry-first-out
        constraints = [
            models.UniqueConstraint(
                fields=["drug", "batch_number"],
                condition=Q(deleted_at__isnull=True),
                name="unique_batch_per_drug",
            ),
            models.CheckConstraint(
                check=Q(quantity_remaining__lte=models.F("quantity_received")),
                name="remaining_not_above_received",
            ),
        ]

    def __str__(self):
        return f"{self.drug} - batch {self.batch_number}"

    @property
    def is_expired(self):
        return self.expiry_date <= timezone.localdate()


class StockMovement(BaseModel):
    """Append-only ledger: every change to stock leaves a row here."""

    class Type(models.TextChoices):
        RECEIPT = "receipt", "Stock received"
        DISPENSE = "dispense", "Dispensed"
        ADJUSTMENT = "adjustment", "Adjustment"
        WRITE_OFF = "write_off", "Expired / damaged"
        RETURN = "return", "Returned to stock"

    batch = models.ForeignKey(StockBatch, on_delete=models.PROTECT, related_name="movements")
    movement_type = models.CharField(max_length=12, choices=Type.choices)
    quantity = models.IntegerField()          # signed: +in, -out
    reference = models.CharField(max_length=50, blank=True)   # visit number, PO number...
    note = models.CharField(max_length=255, blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="stock_movements",
    )

    class Meta:
        ordering = ["-created_at"]


class Dispensing(BaseModel):
    """One pharmacy transaction for a visit."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PARTIAL = "partial", "Partially dispensed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    visit = models.ForeignKey("patients.Visit", on_delete=models.PROTECT, related_name="dispensings")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    dispensed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="dispensings",
    )
    dispensed_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def total(self):
        return sum((i.line_total for i in self.items.all()), Decimal("0"))


class DispensingItem(BaseModel):
    dispensing = models.ForeignKey(Dispensing, on_delete=models.CASCADE, related_name="items")
    # Requires the consultation app (PrescriptionItem). Remove this line until it exists.
    prescription_item = models.ForeignKey(
        "consultation.PrescriptionItem", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="dispensed_items",
    )
    drug = models.ForeignKey(Drug, on_delete=models.PROTECT)
    batch = models.ForeignKey(StockBatch, on_delete=models.PROTECT, related_name="dispensed_items")
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)   # price snapshot for billing

    @property
    def line_total(self):
        return self.unit_price * self.quantity