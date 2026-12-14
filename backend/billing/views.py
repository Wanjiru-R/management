from django.shortcuts import render

# Create your views here.
from django.conf import settings
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import mpesa
from .invoicing import build_invoice, complete_payment, fail_payment
from .models import Invoice, InvoiceItem, Payment, Service
from .serializers import (
    AddItemSerializer, DiscountSerializer, GenerateInvoiceSerializer, InvoiceSerializer,
    ManualPaymentSerializer, MpesaPaymentSerializer, PaymentSerializer, ServiceSerializer,
)

OPEN_INVOICE = (Invoice.Status.DRAFT, Invoice.Status.UNPAID, Invoice.Status.PARTIAL)


class ServiceViewSet(viewsets.ModelViewSet):
    queryset = Service.objects.all()
    serializer_class = ServiceSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ["category", "is_active"]
    search_fields = ["code", "name"]


class InvoiceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Invoice.objects.select_related("visit__patient").prefetch_related("items", "payments")
    serializer_class = InvoiceSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "visit", "payer_type"]
    search_fields = ["invoice_number", "visit__visit_number", "visit__patient__last_name"]
    ordering_fields = ["created_at", "total"]

    @action(detail=False, methods=["post"])
    def generate(self, request):
        """Build or top up the invoice for a visit at billing."""
        s = GenerateInvoiceSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        invoice = build_invoice(s.validated_data["visit"], request.user)
        return Response(self.get_serializer(invoice).data, status=status.HTTP_201_CREATED)

    def _open_invoice(self):
        invoice = self.get_object()
        if invoice.status not in OPEN_INVOICE:
            raise ValidationError("This invoice can no longer be changed.")
        return invoice

    @action(detail=True, methods=["post"])
    def discount(self, request, pk=None):
        invoice = self._open_invoice()
        s = DiscountSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if s.validated_data["discount"] > invoice.subtotal:
            raise ValidationError({"discount": "Discount cannot exceed the subtotal."})
        invoice.discount = s.validated_data["discount"]
        invoice.recalculate()
        return Response(self.get_serializer(invoice).data)

    @action(detail=True, methods=["post"], url_path="add-item")
    def add_item(self, request, pk=None):
        invoice = self._open_invoice()
        s = AddItemSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        svc = s.validated_data["service"]
        InvoiceItem.objects.create(
            invoice=invoice, kind=InvoiceItem.Kind.SERVICE, description=svc.name,
            quantity=s.validated_data["quantity"], unit_price=svc.price, service=svc,
        )
        invoice.recalculate()
        return Response(self.get_serializer(invoice).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        invoice = self._open_invoice()
        if invoice.payments.filter(status=Payment.Status.SUCCESS).exists():
            raise ValidationError("Reverse the payments before cancelling this invoice.")
        invoice.status = Invoice.Status.CANCELLED
        invoice.save()
        return Response(self.get_serializer(invoice).data)


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Payment.objects.select_related("invoice__visit__patient")
    serializer_class = PaymentSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["invoice", "method", "status"]
    ordering_fields = ["created_at", "paid_at", "amount"]

    def create(self, request):
        """Cash, card, SHA and insurance: recorded as paid immediately."""
        s = ManualPaymentSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        with transaction.atomic():
            payment = Payment.objects.create(
                invoice=d["invoice"], method=d["method"], amount=d["amount"],
                reference=d.get("reference", ""), received_by=request.user,
            )
            complete_payment(payment)
        return Response(self.get_serializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def mpesa(self, request):
        """Send an STK push to the patient's phone. The payment stays 'pending' until
        Safaricom calls back."""
        s = MpesaPaymentSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        payment = Payment.objects.create(
            invoice=d["invoice"], method=Payment.Method.MPESA, amount=d["amount"],
            mpesa_phone=d["phone"], received_by=request.user,
        )
        try:
            payment.mpesa_checkout_request_id = mpesa.stk_push(
                d["phone"], d["amount"], d["invoice"].invoice_number
            )
            payment.save()
        except Exception as exc:
            fail_payment(payment, str(exc))
            return Response({"detail": f"M-Pesa request failed: {exc}"}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(self.get_serializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="mpesa-callback",
            permission_classes=[AllowAny], authentication_classes=[])
    def mpesa_callback(self, request):
        expected = getattr(settings, "MPESA_CALLBACK_TOKEN", "")
        if expected and request.query_params.get("token") != expected:
            return Response(status=status.HTTP_403_FORBIDDEN)

        cb = (request.data.get("Body") or {}).get("stkCallback") or {}
        payment = Payment.objects.filter(mpesa_checkout_request_id=cb.get("CheckoutRequestID")).first()
        if payment and payment.status == Payment.Status.PENDING:
            if cb.get("ResultCode") == 0:
                meta = {i.get("Name"): i.get("Value") for i in (cb.get("CallbackMetadata") or {}).get("Item", [])}
                complete_payment(payment, mpesa_receipt=meta.get("MpesaReceiptNumber"))
            else:
                fail_payment(payment, cb.get("ResultDesc", ""))
        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})