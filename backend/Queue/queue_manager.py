"""Queue logic. QueueManager is the Subject of the Observer pattern: any change
to a ticket calls notify(), and every attached observer reacts (SMS today; a
display board or push channel can be attached without touching this class)."""
import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Max, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from patient.flow import advance
from patient.models import Visit

from .models import QueueTicket

log = logging.getLogger(__name__)
T = QueueTicket

OPEN_STATUSES = [T.Status.WAITING, T.Status.CALLED, T.Status.IN_SERVICE]

PREFIX = {
    T.Department.TRIAGE: "T", T.Department.CONSULTATION: "C", T.Department.LAB: "L",
    T.Department.PHARMACY: "P", T.Department.BILLING: "B",
}

# action -> (statuses it may start from, resulting status)
RULES = {
    "start": ({T.Status.WAITING, T.Status.CALLED}, T.Status.IN_SERVICE),
    "complete": ({T.Status.CALLED, T.Status.IN_SERVICE}, T.Status.COMPLETED),
    "skip": ({T.Status.CALLED}, T.Status.SKIPPED),
    "cancel": (set(OPEN_STATUSES), T.Status.CANCELLED),
}


class QueueManager:
    _observers = []

    # ---- Observer plumbing -------------------------------------------------
    @classmethod
    def attach(cls, observer):
        if not any(type(o) is type(observer) for o in cls._observers):
            cls._observers.append(observer)

    @classmethod
    def detach(cls, observer):
        cls._observers = [o for o in cls._observers if o is not observer]

    @classmethod
    def notify(cls, event, ticket):
        for o in cls._observers:
            try:
                o.update(event, ticket)
            except Exception:  # a failed SMS must never break the queue
                log.exception("Queue observer %s failed on %s", type(o).__name__, event)

    # ---- Queue operations --------------------------------------------------
    @classmethod
    def enqueue(cls, visit, department, priority=T.Priority.NORMAL):
        today = timezone.localdate()
        for _ in range(3):  # retry if two clerks grab the same number at once
            try:
                with transaction.atomic():
                    last = (
                        T.all_objects.filter(department=department, queue_date=today)
                        .aggregate(m=Max("number"))["m"] or 0
                    )
                    ticket = T.objects.create(
                        visit=visit, department=department, queue_date=today,
                        number=last + 1, ticket_code=f"{PREFIX[department]}-{last + 1:03d}",
                        priority=priority,
                    )
            except IntegrityError:
                continue
            cls.notify("enqueued", ticket)
            return ticket
        raise ValidationError("Could not issue a queue number, please try again.")

    @staticmethod
    def position_of(ticket):
        if ticket.status != T.Status.WAITING:
            return None
        ahead = (
            T.objects.filter(
                department=ticket.department, queue_date=ticket.queue_date,
                status=T.Status.WAITING,
            )
            .filter(Q(priority__gt=ticket.priority)
                    | Q(priority=ticket.priority, created_at__lt=ticket.created_at))
            .count()
        )
        return ahead + 1

    @classmethod
    @transaction.atomic
    def call_next(cls, department, user, room=""):
        ticket = (
            T.objects.select_for_update()
            .filter(department=department, queue_date=timezone.localdate(), status=T.Status.WAITING)
            .order_by("-priority", "created_at")
            .first()
        )
        if ticket is None:
            return None
        ticket.status = T.Status.CALLED
        ticket.called_by = user
        ticket.called_at = timezone.now()
        ticket.room = room or ticket.room
        ticket.save()
        cls.notify("called", ticket)
        return ticket

    @classmethod
    def act(cls, ticket, action, user=None):
        allowed, target = RULES[action]
        if ticket.status not in allowed:
            raise ValidationError(f"Cannot {action} a ticket that is '{ticket.status}'.")
        ticket.status = target
        now = timezone.now()
        if action == "start":
            ticket.started_at = now
        elif action == "complete":
            ticket.completed_at = now
        ticket.save()
        cls.notify(action, ticket)
        return ticket

    @classmethod
    def set_priority(cls, ticket, priority):
        if ticket.status != T.Status.WAITING:
            raise ValidationError("Only waiting tickets can be re-prioritised.")
        ticket.priority = priority
        ticket.save()
        cls.notify("reordered", ticket)
        return ticket

    @classmethod
    @transaction.atomic
    def transfer(cls, ticket, department):
        if ticket.status not in OPEN_STATUSES:
            raise ValidationError("Only open tickets can be transferred.")
        ticket.status = T.Status.TRANSFERRED
        ticket.save()
        return cls.enqueue(ticket.visit, department, ticket.priority)

    @classmethod
    def start_for_visit(cls, visit, department):
        t = T.objects.filter(
            visit=visit, department=department, status__in=[T.Status.WAITING, T.Status.CALLED]
        ).first()
        if t:
            cls.act(t, "start")

    @classmethod
    @transaction.atomic
    def hand_over(cls, visit, department=None, status=None, priority=T.Priority.NORMAL):
        """Close the visit's open tickets, move the visit to `status`, and (if
        `department` is given) issue a ticket in the next department."""
        if status:
            advance(visit, status)  # raises if the move is illegal
        closing = T.Status.CANCELLED if status == Visit.Status.CANCELLED else T.Status.COMPLETED
        now = timezone.now()
        for t in T.objects.filter(visit=visit, status__in=OPEN_STATUSES):
            t.status = closing
            t.completed_at = now
            t.save()
        return cls.enqueue(visit, department, priority) if department else None


class SMSObserver:
    """Writes a pending SMSLog row; a worker/provider sends it later."""

    def update(self, event, ticket):
        if event not in ("enqueued", "called"):
            return
        if not getattr(settings, "QUEUE_SMS_ENABLED", True):
            return
        from notifications.models import SMSLog
        from notifications.phone import normalize_phone

        visit = ticket.visit
        patient = visit.patient
        dept = ticket.get_department_display()
        if event == "enqueued":
            msg = (f"Hello {patient.first_name}, your {dept} ticket is {ticket.ticket_code}. "
                   f"You are number {QueueManager.position_of(ticket)} in the queue.")
        else:
            where = f" Please go to {ticket.room}." if ticket.room else ""
            msg = f"{patient.first_name}, ticket {ticket.ticket_code} is now being called at {dept}.{where}"
        try:
            phone = normalize_phone(patient.phone)
        except ValueError:
            phone = patient.phone
        SMSLog.objects.create(
            patient=patient, visit=visit, recipient=phone, message=msg,
            triggered_by=ticket.called_by,
        )


QueueManager.attach(SMSObserver())