from django.db import models

# Create your models here.
from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import BaseModel


class QueueTicket(BaseModel):
    class Department(models.TextChoices):
        TRIAGE = "triage", "Triage"
        CONSULTATION = "consultation", "Consultation"
        LAB = "lab", "Laboratory"
        PHARMACY = "pharmacy", "Pharmacy"
        BILLING = "billing", "Billing"

    class Priority(models.IntegerChoices):
        NORMAL = 1, "Normal"
        URGENT = 2, "Urgent"
        EMERGENCY = 3, "Emergency"

    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        CALLED = "called", "Called"
        IN_SERVICE = "in_service", "In service"
        COMPLETED = "completed", "Completed"
        SKIPPED = "skipped", "Skipped"
        TRANSFERRED = "transferred", "Transferred"
        CANCELLED = "cancelled", "Cancelled"

    visit = models.ForeignKey(
        "patients.Visit", on_delete=models.CASCADE, related_name="tickets"
    )
    department = models.CharField(max_length=14, choices=Department.choices)
    queue_date = models.DateField(default=timezone.localdate)
    number = models.PositiveIntegerField()          # resets daily per department
    ticket_code = models.CharField(max_length=10)   # e.g. C-014 for the display board

    priority = models.PositiveSmallIntegerField(
        choices=Priority.choices, default=Priority.NORMAL
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.WAITING
    )
    room = models.CharField(max_length=30, blank=True)  # counter / consulting room

    called_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="called_tickets",
    )
    called_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-priority", "created_at"]  # emergencies first, then FIFO
        constraints = [
            models.UniqueConstraint(
                fields=["department", "queue_date", "number"],
                name="unique_ticket_per_dept_per_day",
            )
        ]
        indexes = [
            models.Index(fields=["department", "queue_date", "status"]),
        ]

    def __str__(self):
        return f"{self.ticket_code} ({self.get_status_display()})"