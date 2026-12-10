from django.db import transaction

from queueing import services as queue_services
from queueing.models import QueueTicket

from .models import TriageAssessment, Vitals

CATEGORY_TO_PRIORITY = {
    TriageAssessment.Category.EMERGENCY: QueueTicket.Priority.EMERGENCY,
    TriageAssessment.Category.URGENT: QueueTicket.Priority.URGENT,
    TriageAssessment.Category.STANDARD: QueueTicket.Priority.NORMAL,
}


@transaction.atomic
def complete_triage(visit, nurse, chief_complaint, category, vitals_data=None, notes=""):
    """Save vitals + assessment, close the triage ticket, and put the patient in the
    consultation queue at the priority the nurse chose."""
    vitals = None
    if vitals_data:
        vitals = Vitals.objects.create(visit=visit, recorded_by=nurse, **vitals_data)

    assessment = TriageAssessment.objects.create(
        visit=visit, nurse=nurse, vitals=vitals,
        chief_complaint=chief_complaint, category=category, notes=notes,
    )

    open_ticket = QueueTicket.objects.select_for_update().filter(
        visit=visit, department=QueueTicket.Department.TRIAGE,
        status__in=[QueueTicket.Status.WAITING, QueueTicket.Status.CALLED, QueueTicket.Status.IN_SERVICE],
    ).first()
    if open_ticket:
        queue_services.complete(open_ticket)

    next_ticket = queue_services.issue_ticket(
        visit, QueueTicket.Department.CONSULTATION, CATEGORY_TO_PRIORITY[category]
    )
    return assessment, next_ticket