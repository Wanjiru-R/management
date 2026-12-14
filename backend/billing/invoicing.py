"""Building invoices from clinical work, and settling payments."""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from consultation.models import Consultation, LabRequest
from core.models import NumberSequence
from patient.models import Visit
from pharmacy.models import DispensingItem
from Queue.queue_manager import QueueManager

from .models import Invoice, InvoiceItem, Payment, Service


def _number(prefix, key):
    year = timezone.now().year
    return f"{prefix}-{year}-{NumberSequence.next(f'{key}:{year}'):06d}"


@transaction.atomic
def build_invoice(visit, user=None):
    """Create (or top up) the visit's invoice with everything not yet billed:
    completed consultations, ordered lab tests and dispensed drugs."""
    invoice = Invoice.objects.filter(visit=visit).exclude(status=Invoice.Status.CANCELLED).first()
    if invoice is None:
        invoice = Invoice.objects.create(
            visit=visit, payer_type=visit.payment_type, created_by=user,
            invoice_number=_number("INV", "invoice"),
        )
    if invoice.status == Invoice.Status.PAID:
        return invoice

    unbilled = Consultation.objects.filter(
        visit=visit, status=Consultation.Status.COMPLETED, invoice_item__isnull=True
    )
    if unbilled.exists():
        fee = Service.objects.filter(code="CONSULT", is_active=True).first()
        if fee is None:
            raise ValidationError("Create a Service with code CONSULT (the consultation fee) first.")
        for c in unbilled:
            InvoiceItem.objects.create(
                invoice=invoice, kind=InvoiceItem.Kind.SERVICE, description=fee.name,
                quantity=1, unit_price=fee.price, service=fee, consultation=c,
            )

    labs = (
        LabRequest.objects.filter(consultation__visit=visit, invoice_item__isnull=True)
        .exclude(status=LabRequest.Status.CANCELLED).select_related("test")
    )
    for lr in labs:
        InvoiceItem.objects.create(
            invoice=invoice, kind=InvoiceItem.Kind.LAB, description=lr.test.name,
            quantity=1, unit_price=lr.test.price, lab_request=lr,
        )

    drugs = DispensingItem.objects.filter(
        dispensing__visit=visit, invoice_item__isnull=True
    ).select_related("drug")
    for di in drugs:
        InvoiceItem.objects.create(
            invoice=invoice, kind=InvoiceItem.Kind.DRUG, description=str(di.drug),
            quantity=di.quantity, unit_price=di.unit_price, dispensing_item=di,
        )

    invoice.recalculate()
    return invoice


@transaction.atomic
def complete_payment(payment, mpesa_receipt=None):
    """Mark a pending payment successful, update the invoice and close the visit
    once the bill is fully paid. Safe to call twice (M-Pesa may retry its callback)."""
    if payment.status != Payment.Status.PENDING:
        return payment
    payment.status = Payment.Status.SUCCESS
    payment.paid_at = timezone.now()
    payment.receipt_number = _number("RCT", "receipt")
    if mpesa_receipt:
        payment.mpesa_receipt = mpesa_receipt
    payment.save()

    invoice = payment.invoice
    invoice.recalculate()
    if invoice.status == Invoice.Status.PAID and invoice.visit.status == Visit.Status.BILLING:
        QueueManager.hand_over(invoice.visit, None, Visit.Status.COMPLETED)
    return payment


def fail_payment(payment, reason=""):
    if payment.status == Payment.Status.PENDING:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = (reason or "")[:255]
        payment.save()
    return payment