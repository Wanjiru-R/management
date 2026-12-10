from django.db import models

# Create your models here.
from datetime import date

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import BaseModel, NumberSequence


class Patient(BaseModel):
    class Sex(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    class PaymentType(models.TextChoices):
        CASH = "cash", "Cash"
        SHA = "sha", "SHA"
        PRIVATE = "private", "Private insurance"

    patient_number = models.CharField(max_length=20, unique=True, editable=False)

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    other_names = models.CharField(max_length=100, blank=True)
    date_of_birth = models.DateField()
    sex = models.CharField(max_length=1, choices=Sex.choices)
    national_id = models.CharField(max_length=20, unique=True, null=True, blank=True)

    phone = models.CharField(max_length=20, db_index=True)
    email = models.EmailField(blank=True)
    county = models.CharField(max_length=60, blank=True)
    address = models.CharField(max_length=255, blank=True)

    next_of_kin_name = models.CharField(max_length=150, blank=True)
    next_of_kin_phone = models.CharField(max_length=20, blank=True)
    next_of_kin_relationship = models.CharField(max_length=50, blank=True)

    blood_group = models.CharField(max_length=3, blank=True)
    allergies = models.TextField(blank=True)

    payment_type = models.CharField(
        max_length=10, choices=PaymentType.choices, default=PaymentType.CASH
    )
    insurance_provider = models.CharField(max_length=100, blank=True)
    insurance_member_number = models.CharField(max_length=50, blank=True)

    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="registered_patients",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["last_name", "first_name"])]

    def __str__(self):
        return f"{self.patient_number} - {self.full_name}"

    @property
    def full_name(self):
        return " ".join(
            p for p in (self.first_name, self.other_names, self.last_name) if p
        )

    @property
    def age(self):
        today = date.today()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    def save(self, *args, **kwargs):
        if not self.patient_number:
            year = timezone.now().year
            seq = NumberSequence.next(f"patient:{year}")
            self.patient_number = f"MF-{year}-{seq:06d}"
        super().save(*args, **kwargs)


class Visit(BaseModel):
    """One hospital attendance. Triage, consultation, pharmacy and billing all link here."""

    class VisitType(models.TextChoices):
        OUTPATIENT = "outpatient", "Outpatient"
        EMERGENCY = "emergency", "Emergency"
        FOLLOW_UP = "follow_up", "Follow-up"

    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        TRIAGE = "triage", "At triage"
        CONSULTATION = "consultation", "In consultation"
        PHARMACY = "pharmacy", "At pharmacy"
        BILLING = "billing", "At billing"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    visit_number = models.CharField(max_length=24, unique=True, editable=False)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="visits"
    )
    visit_type = models.CharField(
        max_length=12, choices=VisitType.choices, default=VisitType.OUTPATIENT
    )
    status = models.CharField(
        max_length=14, choices=Status.choices, default=Status.REGISTERED, db_index=True
    )
    payment_type = models.CharField(
        max_length=10, choices=Patient.PaymentType.choices
    )  # snapshot: patient's cover can change between visits
    reason = models.CharField(max_length=255, blank=True)

    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="registered_visits",
    )
    started_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["status", "started_at"])]

    def __str__(self):
        return f"{self.visit_number} ({self.patient.patient_number})"

    def save(self, *args, **kwargs):
        if not self.visit_number:
            today = timezone.localdate()
            seq = NumberSequence.next(f"visit:{today:%Y%m%d}")
            self.visit_number = f"V{today:%Y%m%d}-{seq:04d}"
        if not self.payment_type:
            self.payment_type = self.patient.payment_type
        super().save(*args, **kwargs)