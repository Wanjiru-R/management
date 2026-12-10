from django.db import transaction
from django.utils import timezone

from consultation.models import Consultation
from core.models import NumberSequence
from patients.models import Visit
from pharmacy.models import DispensingItem

from .models import Invoice, InvoiceItem, Payment, Service

CONSULTATION_FEE_CODE = "CONSULT"   


@transaction.atomic
def generate_invoice(visit, user=None):
    """Create the visit's invoice (once) and add any billable item not yet on it.
    Safe to call repeatedly, e.g. when the patient reaches billing."""
    invoice = Invoice.objects.filter(visit=visit).first()
    if invoice is None:
        year = timezone.now().year
        seq = NumberSequence.next(f"invoice:{year}")
        invoice = Invoice.objects.create(
            visit=visit, payer_type=visit.payment_type,
            invoice_number=f"INV-{year}-{seq:06d}", created_by=user,
        )

    # Consultation fees
    fee = Service.objects.filter(code=CONSULTATION_FEE_CODE, is_active=True).first()
    for c in Consultation.objects.filter(visit=visit, invoice_item__isnull=True):
        if fee is None:
            raise ValueError(f"Add a Service with code '{CONSULTATION_FEE_CODE}' to the price list")
        InvoiceItem.objects.create(
            invoice=invoice, kind=InvoiceItem.Kind.SERVICE, description=fee.name,
            unit_price=fee.price, service=fee, consultation=c,
        )

    # Lab tests
    from consultation.models import LabRequest
    labs = LabRequest.objects.filter(
        consultation__visit=visit, invoice_item__isnull=True
    ).exclude(status=LabRequest.Status.CANCELLED).select_related("test")
    for lr in labs:
        InvoiceItem.objects.create(
            invoice=invoice, kind=InvoiceItem.Kind.LAB, description=lr.test.name,
            unit_price=lr.test.price, lab_request=lr,
        )

    # Dispensed drugs (price was snapshotted at dispensing)
    for di in DispensingItem.objects.filter(
        dispensing__visit=visit, invoice_item__isnull=True
    ).select_related("drug"):
        InvoiceItem.objects.create(
            invoice=invoice, kind=InvoiceItem.Kind.DRUG, description=str(di.drug),
            quantity=di.quantity, unit_price=di.unit_price, dispensing_item=di,
        )

    invoice.recalculate()
    return invoice


def _issue_receipt(payment):
    year = timezone.now().year
    payment.receipt_number = f"RCT-{year}-{NumberSequence.next(f'receipt:{year}'):06d}"


def _close_visit_if_paid(invoice):
    if invoice.status == Invoice.Status.PAID:
        visit = invoice.visit
        visit.status = Visit.Status.COMPLETED
        visit.closed_at = timezone.now()
        visit.save(update_fields=["status", "closed_at", "updated_at"])


@transaction.atomic
def record_payment(invoice, method, amount, user, reference=""):
    """Instant payments: cash, card, insurance/SHA settlement."""
    if amount <= 0 or amount > invoice.balance:
        raise ValueError("Amount must be above zero and not exceed the balance")
    payment = Payment(
        invoice=invoice, method=method, amount=amount, reference=reference,
        status=Payment.Status.SUCCESS, paid_at=timezone.now(), received_by=user,
    )
    _issue_receipt(payment)
    payment.save()
    invoice.recalculate()
    _close_visit_if_paid(invoice)
    return payment


@transaction.atomic
def start_mpesa_payment(invoice, phone, amount, user):
    """Create the pending row. Call Daraja's STK push after this and save the
    CheckoutRequestID it returns in mpesa_checkout_request_id."""
    return Payment.objects.create(
        invoice=invoice, method=Payment.Method.MPESA, amount=amount,
        mpesa_phone=phone, received_by=user,
    )


@transaction.atomic
def confirm_mpesa_payment(checkout_request_id, success, receipt="", reason=""):
    """Call from the Daraja callback view."""
    payment = Payment.objects.select_for_update().get(
        mpesa_checkout_request_id=checkout_request_id
    )
    if payment.status != Payment.Status.PENDING:
        return payment            # callbacks can arrive twice
    if success:
        payment.status = Payment.Status.SUCCESS
        payment.mpesa_receipt = receipt
        payment.paid_at = timezone.now()
        _issue_receipt(payment)
    else:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = reason
    payment.save()
    if success:
        payment.invoice.recalculate()
        _close_visit_if_paid(payment.invoice)
    return payment