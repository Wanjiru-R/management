from decimal import Decimal

from rest_framework import serializers

from patient.models import Visit

from .models import Invoice, InvoiceItem, Payment, Service


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ["id", "code", "name", "category", "price", "is_active"]


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ["id", "kind", "description", "quantity", "unit_price", "total"]
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "method", "amount", "status", "reference", "receipt_number",
            "mpesa_phone", "mpesa_receipt", "failure_reason", "paid_at", "received_by",
            "created_at",
        ]
        read_only_fields = fields


class InvoiceSerializer(serializers.ModelSerializer):
    visit_number = serializers.CharField(source="visit.visit_number", read_only=True)
    patient_name = serializers.CharField(source="visit.patient.full_name", read_only=True)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    items = InvoiceItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "invoice_number", "visit", "visit_number", "patient_name", "status",
            "payer_type", "subtotal", "discount", "total", "amount_paid", "balance",
            "items", "payments", "created_at",
        ]
        read_only_fields = fields


class GenerateInvoiceSerializer(serializers.Serializer):
    visit = serializers.PrimaryKeyRelatedField(queryset=Visit.objects.all())

    def validate_visit(self, visit):
        if visit.status != Visit.Status.BILLING:
            raise serializers.ValidationError("This visit is not at billing.")
        return visit


class DiscountSerializer(serializers.Serializer):
    discount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))


class AddItemSerializer(serializers.Serializer):
    service = serializers.PrimaryKeyRelatedField(queryset=Service.objects.filter(is_active=True))
    quantity = serializers.IntegerField(min_value=1, default=1)


class _PaymentRequestBase(serializers.Serializer):
    invoice = serializers.PrimaryKeyRelatedField(queryset=Invoice.objects.all())
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("1"), required=False)

    def validate(self, attrs):
        invoice = attrs["invoice"]
        if invoice.status not in (Invoice.Status.UNPAID, Invoice.Status.PARTIAL):
            raise serializers.ValidationError("This invoice is not open for payment.")
        amount = attrs.get("amount") or invoice.balance
        if amount > invoice.balance:
            raise serializers.ValidationError({"amount": f"Cannot exceed the balance of {invoice.balance}."})
        attrs["amount"] = amount
        return attrs


class ManualPaymentSerializer(_PaymentRequestBase):
    method = serializers.ChoiceField(choices=[m for m in Payment.Method.choices if m[0] != Payment.Method.MPESA])
    reference = serializers.CharField(required=False, allow_blank=True, max_length=60)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs["method"] in (Payment.Method.SHA, Payment.Method.INSURANCE, Payment.Method.CARD) \
                and not attrs.get("reference"):
            raise serializers.ValidationError({"reference": "Required for SHA, insurance and card payments."})
        return attrs


class MpesaPaymentSerializer(_PaymentRequestBase):
    phone = serializers.CharField()

    def validate_phone(self, value):
        from notifications.phone import normalize_phone
        try:
            return normalize_phone(value)
        except ValueError:
            raise serializers.ValidationError("Enter a valid Kenyan phone number, e.g. 0712345678.")