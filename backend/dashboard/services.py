
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone

from billing.models import Invoice, Payment
from consultation.models import Diagnosis
from patients.models import Patient, Visit
from pharmacy.services import expiring_batches, low_stock_drugs
from queueing.models import QueueTicket


def revenue_on(day):
    total = Payment.objects.filter(
        status=Payment.Status.SUCCESS, paid_at__date=day
    ).aggregate(t=Sum("amount"))["t"]
    return total or Decimal("0")


def _per_day(queryset, field, days):
    rows = (
        queryset.filter(**{f"{field}__date__in": days})
        .values(f"{field}__date").annotate(n=Count("id"))
    )
    counts = {r[f"{field}__date"]: r["n"] for r in rows}
    return [{"date": d.isoformat(), "day": d.strftime("%a"), "count": counts.get(d, 0)} for d in days]


def summary():
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    monday = today - timedelta(days=today.weekday())
    week = [monday + timedelta(days=i) for i in range(7)]

    rev_today, rev_yesterday = revenue_on(today), revenue_on(yesterday)
    change = None
    if rev_yesterday > 0:
        change = round(float((rev_today - rev_yesterday) / rev_yesterday * 100), 1)

    waiting = (
        QueueTicket.objects.filter(queue_date=today, status=QueueTicket.Status.WAITING)
        .values("department").annotate(n=Count("id"))
    )
    outstanding = Invoice.objects.filter(
        status__in=[Invoice.Status.UNPAID, Invoice.Status.PARTIAL]
    )
    top_diagnoses = (
        Diagnosis.objects.filter(created_at__date__gte=today.replace(day=1))
        .values("description").annotate(n=Count("id")).order_by("-n")[:5]
    )

    return {
        "revenue_today": rev_today,
        "revenue_change_pct": change,            # "+9.4% from yesterday"
        "visits_today": Visit.objects.filter(started_at__date=today).count(),
        "new_patients_today": Patient.objects.filter(created_at__date=today).count(),
        "waiting_by_department": {r["department"]: r["n"] for r in waiting},
        "outstanding_invoices": outstanding.count(),
        "outstanding_amount": sum((i.balance for i in outstanding), Decimal("0")),
        "low_stock_count": low_stock_drugs().count(),
        "expiring_soon_count": expiring_batches(90).count(),
        "registrations_this_week": _per_day(Patient.objects.all(), "created_at", week),
        "visits_this_week": _per_day(Visit.objects.all(), "started_at", week),
        "top_diagnoses": list(top_diagnoses),
    }