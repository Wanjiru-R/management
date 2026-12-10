from django.db import models

# Create your models here.
from django.conf import settings
from django.db import models

from core.models import BaseModel


class Consultation(BaseModel):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"

    visit = models.ForeignKey("patients.Visit", on_delete=models.PROTECT, related_name="consultations")
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="consultations")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True)

    presenting_complaint = models.TextField(blank=True)
    history = models.TextField(blank=True)        # history of presenting illness
    examination = models.TextField(blank=True)
    assessment = models.TextField(blank=True)
    plan = models.TextField(blank=True)
    follow_up_date = models.DateField(null=True, blank=True)

    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"Consultation {self.visit.visit_number}"


class Diagnosis(BaseModel):
    class Kind(models.TextChoices):
        PRIMARY = "primary", "Primary"
        SECONDARY = "secondary", "Secondary"

    consultation = models.ForeignKey(Consultation, on_delete=models.CASCADE, related_name="diagnoses")
    icd10_code = models.CharField(max_length=10, blank=True, db_index=True)   # e.g. B50.9
    description = models.CharField(max_length=255)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.PRIMARY)

    class Meta:
        verbose_name_plural = "diagnoses"

    def __str__(self):
        return f"{self.icd10_code} {self.description}".strip()


class Prescription(BaseModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PARTIAL = "partial", "Partially dispensed"
        DISPENSED = "dispensed", "Dispensed"
        CANCELLED = "cancelled", "Cancelled"

    consultation = models.ForeignKey(Consultation, on_delete=models.CASCADE, related_name="prescriptions")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    notes = models.CharField(max_length=255, blank=True)


class PrescriptionItem(BaseModel):
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name="items")
    drug = models.ForeignKey("pharmacy.Drug", on_delete=models.PROTECT)
    dose = models.CharField(max_length=50)             # "1 tablet"
    frequency = models.CharField(max_length=50)        # "twice daily"
    duration_days = models.PositiveSmallIntegerField()
    quantity = models.PositiveIntegerField()           # total units to dispense
    instructions = models.CharField(max_length=255, blank=True)   # "after meals"

    @property
    def quantity_dispensed(self):
        return sum(i.quantity for i in self.dispensed_items.all())

    @property
    def quantity_outstanding(self):
        return max(self.quantity - self.quantity_dispensed, 0)


class LabTest(BaseModel):
    """Lab catalogue; the price feeds billing."""

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150)
    specimen = models.CharField(max_length=50, blank=True)   # blood, urine, stool...
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class LabRequest(BaseModel):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        SAMPLE_TAKEN = "sample_taken", "Sample collected"
        COMPLETED = "completed", "Result ready"
        CANCELLED = "cancelled", "Cancelled"

    consultation = models.ForeignKey(Consultation, on_delete=models.CASCADE, related_name="lab_requests")
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    urgent = models.BooleanField(default=False)
    clinical_notes = models.CharField(max_length=255, blank=True)

    result = models.TextField(blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="lab_results",
    )
    resulted_at = models.DateTimeField(null=True, blank=True)


class Referral(BaseModel):
    consultation = models.ForeignKey(Consultation, on_delete=models.CASCADE, related_name="referrals")
    facility = models.CharField(max_length=150)
    specialty = models.CharField(max_length=100, blank=True)
    reason = models.TextField()
    urgent = models.BooleanField(default=False)