from django.db import models

# Create your models here.
from django.conf import settings
from django.db import models

from core.models import BaseModel


class SMSTemplate(BaseModel):
    """Message text with {placeholders}, e.g.
    'Hello {patient_name}, your visit {visit_number} is confirmed.'"""

    code = models.SlugField(max_length=60, unique=True)   # e.g. "visit_registered"
    name = models.CharField(max_length=100)
    body = models.TextField()
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class SMSLog(BaseModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"

    patient = models.ForeignKey(
        "patients.Patient", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="sms_logs",
    )
    visit = models.ForeignKey(
        "patients.Visit", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="sms_logs",
    )
    template = models.ForeignKey(SMSTemplate, null=True, blank=True, on_delete=models.SET_NULL)

    recipient = models.CharField(max_length=20)     # +2547XXXXXXXX
    message = models.TextField()                    # final rendered text
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)

    provider_message_id = models.CharField(max_length=100, blank=True)
    provider_status = models.CharField(max_length=50, blank=True)
    cost = models.CharField(max_length=30, blank=True)   # providers return e.g. "KES 0.8000"
    error = models.TextField(blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="sms_sent",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]


class ScheduledSMS(BaseModel):
    """Future messages: follow-up reminders, collect-your-results notices."""

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        SENT = "sent", "Sent"
        CANCELLED = "cancelled", "Cancelled"

    patient = models.ForeignKey("patients.Patient", on_delete=models.CASCADE, related_name="scheduled_sms")
    template = models.ForeignKey(SMSTemplate, on_delete=models.PROTECT)
    context = models.JSONField(default=dict, blank=True)   # extra placeholder values
    send_at = models.DateTimeField(db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)
    sms_log = models.OneToOneField(SMSLog, null=True, blank=True, on_delete=models.SET_NULL)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        ordering = ["send_at"]