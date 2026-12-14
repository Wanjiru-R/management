"""Visit life cycle: one place that decides which status changes are legal."""
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Visit

S = Visit.Status

ALLOWED = {
    S.REGISTERED: {S.TRIAGE, S.CONSULTATION, S.CANCELLED},   # emergencies skip triage
    S.TRIAGE: {S.CONSULTATION, S.CANCELLED},
    S.CONSULTATION: {S.PHARMACY, S.BILLING, S.CANCELLED},
    S.PHARMACY: {S.BILLING, S.CANCELLED},
    S.BILLING: {S.COMPLETED, S.CANCELLED},
    S.COMPLETED: set(),
    S.CANCELLED: set(),
}


def advance(visit, new_status):
    if new_status not in ALLOWED[visit.status]:
        raise ValidationError(
            f"A visit cannot move from '{visit.status}' to '{new_status}'."
        )
    visit.status = new_status
    if new_status in (S.COMPLETED, S.CANCELLED):
        visit.closed_at = timezone.now()
    visit.save()
    return visit