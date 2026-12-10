from django.db import models

# Create your models here.
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q, Sum

from core.models import BaseModel

ZERO = Decimal("0.00")


class Service(BaseModel):
    """Price list for non-drug, non-lab charges (consultation, registration, procedures)."""

    class Category(models.TextChoices):
        REGISTRATION = "registration", "Registration"
        CONSULTATION = "consultation", "Consultation"
        PROCEDURE = "procedure", "Procedure"
        NURSING = "nursing", "Nursing"
        OTHER = "other", "Other"

    code = models.CharField(max_length=20, unique=True)      # e.g. CONSULT
    name = models.CharField(max_length=150)
    category = models.CharField(max_length=14, choices=Category.choices, default=Category.OTHER)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return f"{self.name} (KSh {self.price})"


class Invoice(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        UNPAID = "unpaid", "Unpaid"
        PARTIAL = "partially_paid", "Partially paid"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    invoice_number = models.CharField(max_length=20, unique=True, editable=False)
    visit = models.OneToOneField("patients.Visit", on_delete=models.PROTECT, related_name="invoice")
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.DRAFT, db_index=True)
    payer_type = models.CharField(max_length=10)     # snapshot of visit.payment_type

    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.invoice_number

    @property
    def balance(self):
        return self.total - self.amount_paid

    def recalculate(self, save=True):
        self.subtotal = self.items.aggregate(t=Sum("total"))["t"] or ZERO
        self.total = max(self.subtotal - self.discount, ZERO)
        self.amount_paid = (
            self.payments.filter(status=Payment.Status.SUCCESS).aggregate(t=Sum("amount"))["t"] or ZERO
        )
        if self.status != self.Status.CANCELLED:
            if self.total > 0 and self.amount_paid >= self.total:
                self.status = self.Status.PAID
            elif self.amount_paid > 0:
                self.status = self.Status.PARTIAL
            elif self.total > 0:
                self.status = self.Status.UNPAID
            else:
                self.status = self.Status.DRAFT
        if save:
            self.save()


class InvoiceItem(BaseModel):
    class Kind(models.TextChoices):
        SERVICE = "service", "Service"
        DRUG = "drug", "Medication"
        LAB = "lab", "Laboratory"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    description = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2, editable=False)

    # What generated this line. OneToOne stops the same source being billed twice.
    service = models.ForeignKey(Service, null=True, blank=True, on_delete=models.PROTECT)
    consultation = models.OneToOneField(
        "consultation.Consultation", null=True, blank=True,
        on_delete=models.PROTECT, related_name="invoice_item",
    )
    lab_request = models.OneToOneField(
        "consultation.LabRequest", null=True, blank=True,
        on_delete=models.PROTECT, related_name="invoice_item",
    )
    dispensing_item = models.OneToOneField(
        "pharmacy.DispensingItem", null=True, blank=True,
        on_delete=models.PROTECT, related_name="invoice_item",
    )

    def save(self, *args, **kwargs):
        self.total = self.unit_price * self.quantity
        super().save(*args, **kwargs)


class Payment(BaseModel):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        MPESA = "mpesa", "M-Pesa"
        SHA = "sha", "SHA"
        INSURANCE = "insurance", "Private insurance"
        CARD = "card", "Card"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Successful"
        FAILED = "failed", "Failed"
        REVERSED = "reversed", "Reversed"

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=10, choices=Method.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    reference = models.CharField(max_length=60, blank=True)      # cheque no, claim no, card slip
    receipt_number = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)

    # M-Pesa (Daraja STK push)
    mpesa_phone = models.CharField(max_length=20, blank=True)
    mpesa_checkout_request_id = models.CharField(max_length=100, blank=True, db_index=True)
    mpesa_receipt = models.CharField(max_length=30, null=True, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)

    paid_at = models.DateTimeField(null=True, blank=True, db_index=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="payments_received"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["mpesa_receipt"],
                condition=Q(mpesa_receipt__isnull=False),
                name="unique_mpesa_receipt",
            )
        ]