from django.shortcuts import render

# Create your views here.
from django.db import transaction
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from patient.models import Visit
from Queue.models import QueueTicket
from Queue.queue_manager import QueueManager

from .models import (
    Consultation, Diagnosis, LabRequest, LabTest, Prescription, Referral,
)
from .serializers import (
    ConsultationSerializer, DiagnosisSerializer, LabRequestSerializer, LabResultSerializer,
    LabTestSerializer, PrescriptionSerializer, ReferralSerializer,
)


class ConsultationViewSet(viewsets.ModelViewSet):
    queryset = Consultation.objects.select_related("visit__patient").prefetch_related(
        "diagnoses", "prescriptions__items__drug", "lab_requests__test", "referrals"
    )
    serializer_class = ConsultationSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["visit", "doctor", "status"]
    search_fields = ["visit__visit_number", "visit__patient__first_name", "visit__patient__last_name"]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    @transaction.atomic
    def perform_create(self, serializer):
        consultation = serializer.save(doctor=self.request.user)
        QueueManager.start_for_visit(consultation.visit, QueueTicket.Department.CONSULTATION)

    def perform_update(self, serializer):
        if serializer.instance.status == Consultation.Status.COMPLETED:
            raise ValidationError("A completed consultation cannot be edited.")
        serializer.save()

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Close the consultation and send the patient to pharmacy (if anything was
        prescribed) or straight to billing."""
        consultation = self.get_object()
        if consultation.status != Consultation.Status.IN_PROGRESS:
            raise ValidationError("This consultation is not in progress.")
        visit = consultation.visit
        with transaction.atomic():
            consultation.status = Consultation.Status.COMPLETED
            consultation.completed_at = timezone.now()
            consultation.save()
            has_rx = (
                Prescription.objects.filter(consultation__visit=visit)
                .exclude(status=Prescription.Status.CANCELLED).exists()
            )
            if has_rx:
                QueueManager.hand_over(visit, QueueTicket.Department.PHARMACY, Visit.Status.PHARMACY)
            else:
                QueueManager.hand_over(visit, QueueTicket.Department.BILLING, Visit.Status.BILLING)
        return Response(self.get_serializer(consultation).data)


class DiagnosisViewSet(viewsets.ModelViewSet):
    queryset = Diagnosis.objects.all()
    serializer_class = DiagnosisSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["consultation", "kind"]


class PrescriptionViewSet(viewsets.ModelViewSet):
    queryset = Prescription.objects.prefetch_related("items__drug")
    serializer_class = PrescriptionSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["consultation", "consultation__visit", "status"]
    http_method_names = ["get", "post", "patch", "head", "options"]


class ReferralViewSet(viewsets.ModelViewSet):
    queryset = Referral.objects.all()
    serializer_class = ReferralSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["consultation", "urgent"]


class LabTestViewSet(viewsets.ModelViewSet):
    queryset = LabTest.objects.all()
    serializer_class = LabTestSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ["is_active", "specimen"]
    search_fields = ["code", "name"]


class LabRequestViewSet(viewsets.ModelViewSet):
    queryset = LabRequest.objects.select_related("test", "consultation__visit__patient")
    serializer_class = LabRequestSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["consultation", "consultation__visit", "status", "urgent", "test"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    @action(detail=True, methods=["post"], url_path="collect-sample")
    def collect_sample(self, request, pk=None):
        lr = self.get_object()
        if lr.status != LabRequest.Status.REQUESTED:
            raise ValidationError("A sample can only be collected for a requested test.")
        lr.status = LabRequest.Status.SAMPLE_TAKEN
        lr.save()
        return Response(self.get_serializer(lr).data)

    @action(detail=True, methods=["post"])
    def result(self, request, pk=None):
        lr = self.get_object()
        if lr.status not in (LabRequest.Status.REQUESTED, LabRequest.Status.SAMPLE_TAKEN):
            raise ValidationError("This request cannot take a result.")
        s = LabResultSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        lr.result = s.validated_data["result"]
        lr.status = LabRequest.Status.COMPLETED
        lr.performed_by = request.user
        lr.resulted_at = timezone.now()
        lr.save()
        return Response(self.get_serializer(lr).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        lr = self.get_object()
        if lr.status == LabRequest.Status.COMPLETED:
            raise ValidationError("A completed test cannot be cancelled.")
        lr.status = LabRequest.Status.CANCELLED
        lr.save()
        return Response(self.get_serializer(lr).data)