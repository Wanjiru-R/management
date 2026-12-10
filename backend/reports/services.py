from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone

from billing.models import Invoice, InvoiceItem, Payment
from consultation.models import Diagnosis
from patients.models import Patient
from pharmacy.models import Drug
from queueing.models import QueueTicket

from .models import ReportRun


def log_run(report_type, params, user, rows, export_format=ReportRun.Format.JSON):
    return ReportRun.objects.create(
        report_type=report_type, parameters=params, generated_by=user,
        row_count=rows, export_format=export_format,
    )


def revenue_report(start, end):
    paid = Payment.objects.filter(
        status=Payment.Status.SUCCESS, paid_at__date__gte=start, paid_at__date__lte=end
    )
    billed = InvoiceItem.objects.filter(
        invoice__created_at__date__gte=start, invoice__created_at__date__lte=end
    ).exclude(invoice__status=Invoice.Status.CANCELLED)
    return {
        "collected_total": paid.aggregate(t=Sum("amount"))["t"] or 0,
        "by_day": list(
            paid.annotate(day=TruncDate("paid_at")).values("day")
            .annotate(total=Sum("amount"), payments=Count("id")).order_by("day")
        ),
        "by_method": list(paid.values("method").annotate(total=Sum("amount"), payments=Count("id")).order_by("-total")),
        # Billed (not necessarily collected) split into services / drugs / lab
        "billed_by_category": list(billed.values("kind").annotate(total=Sum("total")).order_by("-total")),
    }


def registrations_report(start, end):
    qs = Patient.objects.filter(created_at__date__gte=start, created_at__date__lte=end)
    return {
        "total": qs.count(),
        "by_day": list(qs.annotate(day=TruncDate("created_at")).values("day").annotate(count=Count("id")).order_by("day")),
        "by_sex": list(qs.values("sex").annotate(count=Count("id"))),
        "by_payment_type": list(qs.values("payment_type").annotate(count=Count("id"))),
    }


def diagnoses_report(start, end, limit=10):
    return list(
        Diagnosis.objects.filter(created_at__date__gte=start, created_at__date__lte=end)
        .values("icd10_code", "description").annotate(count=Count("id")).order_by("-count")[:limit]
    )


def stock_report():
    today = timezone.localdate()
    drugs = (
        Drug.objects.filter(is_active=True)
        .annotate(in_stock=Coalesce(Sum(
            "batches__quantity_remaining",
            filter=Q(batches__expiry_date__gt=today, batches__deleted_at__isnull=True),
        ), 0))
        .order_by("generic_name")
    )
    return [
        {
            "drug": str(d), "in_stock": d.in_stock, "reorder_level": d.reorder_level,
            "needs_reorder": d.in_stock <= d.reorder_level,
        }
        for d in drugs
    ]


def queue_performance_report(start, end):
    """Average wait (ticket issued -> called) and service time (started -> completed)."""
    dur = lambda expr: ExpressionWrapper(expr, output_field=DurationField())
    rows = (
        QueueTicket.objects.filter(queue_date__gte=start, queue_date__lte=end)
        .values("department")
        .annotate(
            tickets=Count("id"),
            skipped=Count("id", filter=Q(status=QueueTicket.Status.SKIPPED)),
            avg_wait=Avg(dur(F("called_at") - F("created_at")), filter=Q(called_at__isnull=False)),
            avg_service=Avg(dur(F("completed_at") - F("started_at")),
                            filter=Q(started_at__isnull=False, completed_at__isnull=False)),
        )
    )
    minutes = lambda d: round(d.total_seconds() / 60, 1) if d else None
    return [
        {
            "department": r["department"], "tickets": r["tickets"], "skipped": r["skipped"],
            "avg_wait_minutes": minutes(r["avg_wait"]),
            "avg_service_minutes": minutes(r["avg_service"]),
        }
        for r in rows
    ]


def outstanding_invoices_report():
    invoices = Invoice.objects.filter(
        status__in=[Invoice.Status.UNPAID, Invoice.Status.PARTIAL]
    ).select_related("visit__patient").order_by("created_at")
    return [
        {
            "invoice": i.invoice_number, "patient": i.visit.patient.full_name,
            "patient_number": i.visit.patient.patient_number, "payer_type": i.payer_type,
            "total": i.total, "paid": i.amount_paid, "balance": i.balance,
            "age_days": (timezone.now() - i.created_at).days,
        }
        for i in invoices
    ]