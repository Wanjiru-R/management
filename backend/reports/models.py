from django.db import models
from core.models import BaseModel

# Create your models here.
from django.conf import settings
from django.db import models




class ReportRun(BaseModel):
    """Audit trail of generated or exported reports. The reports themselves are
    computed live from the other apps (see services.py), so nothing is duplicated."""

    class Type(models.TextChoices):
        REVENUE = "revenue", "Revenue"
        REGISTRATIONS = "registrations", "Patient registrations"
        DIAGNOSES = "diagnoses", "Top diagnoses"
        STOCK = "stock", "Pharmacy stock"
        QUEUE = "queue_performance", "Queue performance"
        OUTSTANDING = "outstanding", "Outstanding invoices"

    class Format(models.TextChoices):
        JSON = "json", "On screen"
        CSV = "csv", "CSV"
        PDF = "pdf", "PDF"

    report_type = models.CharField(max_length=20, choices=Type.choices, db_index=True)
    parameters = models.JSONField(default=dict, blank=True)    # {"start": "...", "end": "..."}
    export_format = models.CharField(max_length=4, choices=Format.choices, default=Format.JSON)
    row_count = models.PositiveIntegerField(default=0)
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="report_runs"
    )

    class Meta:
        ordering = ["-created_at"]