from django.db import models

# Create your models here.
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import BaseModel


class Vitals(BaseModel):
   

    visit = models.ForeignKey("patients.Visit", on_delete=models.CASCADE, related_name="vitals")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    recorded_at = models.DateTimeField(default=timezone.now)

    systolic = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(40), MaxValueValidator(300)])
    diastolic = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(20), MaxValueValidator(200)])
    pulse = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(20), MaxValueValidator(300)])
    respiratory_rate = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(4), MaxValueValidator(80)])
    temperature_c = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True, validators=[MinValueValidator(Decimal("30")), MaxValueValidator(Decimal("45"))])
    spo2 = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(50), MaxValueValidator(100)])
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    blood_glucose = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)  # mmol/L
    pain_score = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MaxValueValidator(10)])

    class Meta:
        ordering = ["-recorded_at"]
        verbose_name_plural = "vitals"

    @property
    def bmi(self):
        if self.weight_kg and self.height_cm:
            m = self.height_cm / 100
            return round(self.weight_kg / (m * m), 1)
        return None

    def alerts(self):
        # """Quick flags for the nurse's screen, using adult cut-offs only.
        # Children need age-specific ranges, and a clinician makes the final call."""
        flags = []
        if self.temperature_c is not None and self.temperature_c >= Decimal("38"):
            flags.append("Fever")
        if self.spo2 is not None and self.spo2 < 94:
            flags.append("Low oxygen saturation")
        if self.systolic and self.diastolic and (self.systolic >= 180 or self.diastolic >= 120):
            flags.append("Severely high blood pressure")
        elif self.systolic and self.diastolic and (self.systolic >= 140 or self.diastolic >= 90):
            flags.append("High blood pressure")
        if self.systolic is not None and self.systolic < 90:
            flags.append("Low blood pressure")
        if self.pulse is not None and (self.pulse > 120 or self.pulse < 50):
            flags.append("Abnormal pulse")
        if self.respiratory_rate is not None and (self.respiratory_rate > 24 or self.respiratory_rate < 10):
            flags.append("Abnormal respiratory rate")
        return flags


class TriageAssessment(BaseModel):
    class Category(models.TextChoices):
        EMERGENCY = "emergency", "Emergency"
        URGENT = "urgent", "Urgent"
        STANDARD = "standard", "Standard"

    visit = models.ForeignKey("patients.Visit", on_delete=models.CASCADE, related_name="triage_assessments")
    nurse = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="triage_assessments")
    vitals = models.ForeignKey(Vitals, null=True, blank=True, on_delete=models.SET_NULL, related_name="assessments")
    chief_complaint = models.TextField()
    category = models.CharField(max_length=10, choices=Category.choices, default=Category.STANDARD, db_index=True)
    notes = models.TextField(blank=True)
    assessed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-assessed_at"]