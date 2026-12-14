from django.shortcuts import render

# Create your views here.
from datetime import timedelta

from django.db import transaction
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from consultation.models import Prescription, PrescriptionItem
from patient.models import Visit
from Queue.models import QueueTicket
from Queue.queue_manager import QueueManager

from .models import Dispensing, DispensingItem, Drug, StockBatch, StockMovement
from .serializers import (
    DispenseInputSerializer, DispensingSerializer, DrugSerializer, StockAdjustSerializer,
    StockBatchSerializer, StockMovementSerializer,
)


class DrugViewSet(viewsets.ModelViewSet):
    queryset = Drug.objects.all()
    serializer_class = DrugSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["form", "category", "is_active", "prescription_only"]
    search_fields = ["generic_name", "brand_name", "category"]
    ordering_fields = ["generic_name", "unit_price"]

    @action(detail=False, methods=["get"], url_path="low-stock")
    def low_stock(self, request):
        today = timezone.localdate()
        qs = (
            Drug.objects.filter(is_active=True)
            .annotate(stock=Coalesce(Sum(
                "batches__quantity_remaining",
                filter=Q(batches__expiry_date__gt=today, batches__deleted_at__isnull=True),
            ), 0))
            .filter(stock__lte=F("reorder_level"))
        )
        return Response(DrugSerializer(qs, many=True).data)


class StockBatchViewSet(viewsets.ModelViewSet):
    queryset = StockBatch.objects.select_related("drug")
    serializer_class = StockBatchSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["drug", "supplier"]
    ordering_fields = ["expiry_date", "received_at"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    @transaction.atomic
    def perform_create(self, serializer):
        batch = serializer.save(received_by=self.request.user)
        StockMovement.objects.create(
            batch=batch, movement_type=StockMovement.Type.RECEIPT,
            quantity=batch.quantity_received, reference=batch.batch_number,
            performed_by=self.request.user,
        )

    @action(detail=False, methods=["get"])
    def expiring(self, request):
        days = int(request.query_params.get("days", 90))
        limit = timezone.localdate() + timedelta(days=days)
        qs = self.get_queryset().filter(quantity_remaining__gt=0, expiry_date__lte=limit).order_by("expiry_date")
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def adjust(self, request, pk=None):
        batch = StockBatch.objects.select_for_update().get(pk=self.get_object().pk)
        s = StockAdjustSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        qty = s.validated_data["quantity"]
        new_remaining = batch.quantity_remaining + qty
        if new_remaining < 0:
            raise ValidationError("That would take the batch below zero.")
        if new_remaining > batch.quantity_received:
            raise ValidationError("Remaining cannot exceed the quantity received.")
        batch.quantity_remaining = new_remaining
        batch.save()
        StockMovement.objects.create(
            batch=batch, movement_type=s.validated_data["movement_type"], quantity=qty,
            note=s.validated_data["note"], performed_by=request.user,
        )
        return Response(self.get_serializer(batch).data)


class StockMovementViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = StockMovement.objects.select_related("batch__drug")
    serializer_class = StockMovementSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["batch", "batch__drug", "movement_type"]


class DispensingViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin, viewsets.GenericViewSet,
):
    queryset = Dispensing.objects.select_related("visit__patient").prefetch_related("items__drug", "items__batch")
    serializer_class = DispensingSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["visit", "status"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    @transaction.atomic
    def perform_create(self, serializer):
        d = serializer.save()
        QueueManager.start_for_visit(d.visit, QueueTicket.Department.PHARMACY)

    # ---- helpers ------------------------------------------------------------
    @staticmethod
    def _allocate(dispensing, prescription_item, qty, user):
        """First-expiry-first-out across unexpired batches."""
        drug = prescription_item.drug
        batches = (
            StockBatch.objects.select_for_update()
            .filter(drug=drug, quantity_remaining__gt=0, expiry_date__gt=timezone.localdate())
            .order_by("expiry_date", "created_at")
        )
        need = qty
        for batch in batches:
            take = min(need, batch.quantity_remaining)
            DispensingItem.objects.create(
                dispensing=dispensing, prescription_item=prescription_item, drug=drug,
                batch=batch, quantity=take, unit_price=drug.unit_price,
            )
            batch.quantity_remaining -= take
            batch.save()
            StockMovement.objects.create(
                batch=batch, movement_type=StockMovement.Type.DISPENSE, quantity=-take,
                reference=dispensing.visit.visit_number, performed_by=user,
            )
            need -= take
            if need == 0:
                break
        if need:
            raise ValidationError(f"Not enough unexpired stock of {drug}. Short by {need}.")

    @staticmethod
    def _visit_items(visit):
        return PrescriptionItem.objects.filter(
            prescription__consultation__visit=visit
        ).exclude(prescription__status=Prescription.Status.CANCELLED).select_related("drug")

    def _refresh(self, dispensing, user):
        visit = dispensing.visit
        items = list(self._visit_items(visit))
        all_done = all(i.quantity_outstanding == 0 for i in items)
        for rx in Prescription.objects.filter(consultation__visit=visit).exclude(
            status=Prescription.Status.CANCELLED
        ):
            its = list(rx.items.all())
            if all(i.quantity_outstanding == 0 for i in its):
                rx.status = Prescription.Status.DISPENSED
            elif any(i.quantity_dispensed > 0 for i in its):
                rx.status = Prescription.Status.PARTIAL
            rx.save()
        dispensing.status = Dispensing.Status.COMPLETED if all_done else Dispensing.Status.PARTIAL
        dispensing.dispensed_by = user
        dispensing.dispensed_at = timezone.now()
        dispensing.save()
        if all_done:
            QueueManager.hand_over(visit, QueueTicket.Department.BILLING, Visit.Status.BILLING)

    def _require_open(self, dispensing):
        if dispensing.status not in (Dispensing.Status.PENDING, Dispensing.Status.PARTIAL):
            raise ValidationError("This dispensing is already closed.")

    # ---- actions ------------------------------------------------------------
    @action(detail=True, methods=["get"])
    def outstanding(self, request, pk=None):
        """What is still to be handed over for this visit."""
        d = self.get_object()
        rows = [
            {
                "prescription_item": i.id, "drug": str(i.drug), "dose": i.dose,
                "frequency": i.frequency, "instructions": i.instructions,
                "prescribed": i.quantity, "dispensed": i.quantity_dispensed,
                "outstanding": i.quantity_outstanding, "in_stock": i.drug.stock_quantity,
            }
            for i in self._visit_items(d.visit)
        ]
        return Response(rows)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def dispense(self, request, pk=None):
        d = self.get_object()
        self._require_open(d)
        s = DispenseInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        for line in s.validated_data["items"]:
            pi, qty = line["prescription_item"], line["quantity"]
            if pi.prescription.consultation.visit_id != d.visit_id:
                raise ValidationError("A prescription item does not belong to this visit.")
            if pi.prescription.status == Prescription.Status.CANCELLED:
                raise ValidationError(f"The prescription for {pi.drug} was cancelled.")
            if qty > pi.quantity_outstanding:
                raise ValidationError(f"{pi.drug}: only {pi.quantity_outstanding} left to dispense.")
            self._allocate(d, pi, qty, request.user)
        self._refresh(d, request.user)
        return Response(self.get_serializer(d).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def finalize(self, request, pk=None):
        """Close with whatever was dispensed (e.g. out of stock) and send to billing."""
        d = self.get_object()
        self._require_open(d)
        d.status = Dispensing.Status.COMPLETED
        d.dispensed_by = request.user
        d.dispensed_at = timezone.now()
        d.save()
        QueueManager.hand_over(d.visit, QueueTicket.Department.BILLING, Visit.Status.BILLING)
        return Response(self.get_serializer(d).data)