from django.shortcuts import render

# Create your views here.
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from patient.models import Visit
from Queue.models import QueueTicket
from Queue.queue_manager import QueueManager

from .models import TriageAssessment, Vitals
from .serializers import TriageAssessmentSerializer, TriageSubmitSerializer, VitalsSerializer

PRIORITY_BY_CATEGORY = {
    TriageAssessment.Category.EMERGENCY: QueueTicket.Priority.EMERGENCY,
    TriageAssessment.Category.URGENT: QueueTicket.Priority.URGENT,
    TriageAssessment.Category.STANDARD: QueueTicket.Priority.NORMAL,
}


class VitalsViewSet(viewsets.ModelViewSet):
    """Record or correct vitals on their own (e.g. a repeat reading)."""

    queryset = Vitals.objects.select_related("visit__patient")
    serializer_class = VitalsSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["visit"]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def perform_create(self, serializer):
        serializer.save(recorded_by=self.request.user)


class TriageAssessmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """POST once per patient: saves vitals + assessment, then moves the visit to the
    consultation queue with a priority taken from the triage category."""

    queryset = TriageAssessment.objects.select_related("visit__patient", "vitals")
    serializer_class = TriageAssessmentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["visit", "category", "nurse"]

    def create(self, request):
        s = TriageSubmitSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        visit = d["visit"]
        with transaction.atomic():
            vitals = None
            if d.get("vitals"):
                vitals = Vitals.objects.create(visit=visit, recorded_by=request.user, **d["vitals"])
            assessment = TriageAssessment.objects.create(
                visit=visit, nurse=request.user, vitals=vitals,
                chief_complaint=d["chief_complaint"], category=d["category"],
                notes=d.get("notes", ""),
            )
            QueueManager.hand_over(
                visit, QueueTicket.Department.CONSULTATION, Visit.Status.CONSULTATION,
                PRIORITY_BY_CATEGORY[d["category"]],
            )
        return Response(TriageAssessmentSerializer(assessment).data, status=status.HTTP_201_CREATED)