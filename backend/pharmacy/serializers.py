from django.utils import timezone
from rest_framework import serializers

from consultation.models import PrescriptionItem
from patient.models import Visit

from .models import Dispensing, DispensingItem, Drug, StockBatch, StockMovement


class DrugSerializer(serializers.ModelSerializer):
    stock_quantity = serializers.IntegerField(read_only=True)
    low_stock = serializers.SerializerMethodField()

    class Meta:
        model = Drug
        exclude = ["deleted_at"]

    def get_low_stock(self, obj):
        return obj.stock_quantity <= obj.reorder_level


class StockBatchSerializer(serializers.ModelSerializer):
    drug_name = serializers.SerializerMethodField()
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = StockBatch
        exclude = ["deleted_at"]
        read_only_fields = ["received_by"]
        extra_kwargs = {"quantity_remaining": {"required": False}}

    def get_drug_name(self, obj):
        return str(obj.drug)

    def validate(self, attrs):
        if self.instance is None:
            if attrs["expiry_date"] <= timezone.localdate():
                raise serializers.ValidationError({"expiry_date": "Cannot receive stock that has already expired."})
            attrs.setdefault("quantity_remaining", attrs["quantity_received"])
            if attrs["quantity_remaining"] > attrs["quantity_received"]:
                raise serializers.ValidationError("Remaining cannot exceed quantity received.")
        elif {"quantity_received", "quantity_remaining"} & attrs.keys():
            raise serializers.ValidationError("Change stock levels with the 'adjust' action so the ledger stays correct.")
        return attrs


class StockAdjustSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(help_text="Signed: +add, -remove")
    movement_type = serializers.ChoiceField(
        choices=[StockMovement.Type.ADJUSTMENT, StockMovement.Type.WRITE_OFF],
        default=StockMovement.Type.ADJUSTMENT,
    )
    note = serializers.CharField(max_length=255)

    def validate_quantity(self, value):
        if value == 0:
            raise serializers.ValidationError("Quantity cannot be zero.")
        return value


class StockMovementSerializer(serializers.ModelSerializer):
    drug_name = serializers.SerializerMethodField()

    class Meta:
        model = StockMovement
        fields = [
            "id", "batch", "drug_name", "movement_type", "quantity", "reference",
            "note", "performed_by", "created_at",
        ]
        read_only_fields = fields

    def get_drug_name(self, obj):
        return str(obj.batch.drug)


class DispensingItemSerializer(serializers.ModelSerializer):
    drug_name = serializers.SerializerMethodField()
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = DispensingItem
        fields = [
            "id", "prescription_item", "drug", "drug_name", "batch", "batch_number",
            "quantity", "unit_price", "line_total",
        ]
        read_only_fields = fields

    def get_drug_name(self, obj):
        return str(obj.drug)


class DispensingSerializer(serializers.ModelSerializer):
    visit_number = serializers.CharField(source="visit.visit_number", read_only=True)
    patient_name = serializers.CharField(source="visit.patient.full_name", read_only=True)
    items = DispensingItemSerializer(many=True, read_only=True)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Dispensing
        fields = [
            "id", "visit", "visit_number", "patient_name", "status", "dispensed_by",
            "dispensed_at", "notes", "items", "total", "created_at",
        ]
        read_only_fields = ["id", "status", "dispensed_by", "dispensed_at", "created_at"]

    def validate_visit(self, visit):
        if self.instance is not None:
            if visit != self.instance.visit:
                raise serializers.ValidationError("The visit cannot be changed.")
            return visit
        if visit.status != Visit.Status.PHARMACY:
            raise serializers.ValidationError("This visit is not at the pharmacy.")
        if Dispensing.objects.filter(
            visit=visit, status__in=[Dispensing.Status.PENDING, Dispensing.Status.PARTIAL]
        ).exists():
            raise serializers.ValidationError("There is already an open dispensing for this visit.")
        return visit


class DispenseLineSerializer(serializers.Serializer):
    prescription_item = serializers.PrimaryKeyRelatedField(queryset=PrescriptionItem.objects.all())
    quantity = serializers.IntegerField(min_value=1)


class DispenseInputSerializer(serializers.Serializer):
    items = DispenseLineSerializer(many=True, allow_empty=False)