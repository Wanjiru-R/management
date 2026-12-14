from django.db import transaction
from django.db.models import Prefetch
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from Queue.models import QueueTicket
from Queue.queue_manager import OPEN_STATUSES, QueueManager

from .models import Patient, Visit
from .serializers import PatientListSerializer, PatientSerializer, VisitSerializer

Dept = QueueTicket.Department
Prio = QueueTicket.Priority


class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["sex", "payment_type", "county"]
    search_fields = ["patient_number", "first_name", "last_name", "phone", "national_id"]
    ordering_fields = ["created_at", "last_name", "first_name"]
    # Clinical records are not hard-deleted through the API
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_serializer_class(self):
        return PatientListSerializer if self.action == "list" else PatientSerializer

    def perform_create(self, serializer):
        serializer.save(registered_by=self.request.user)

    @action(detail=True, methods=["get"])
    def visits(self, request, pk=None):
        patient = self.get_object()
        qs = patient.visits.select_related("patient").order_by("-started_at")
        return Response(VisitSerializer(qs, many=True, context={"request": request}).data)


class VisitViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Registering a visit puts the patient straight into the triage queue
    (emergencies go to consultation with top priority)."""

    queryset = Visit.objects.select_related("patient")
    serializer_class = VisitSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "visit_type", "patient", "payment_type"]
    search_fields = [
        "visit_number", "patient__patient_number", "patient__first_name",
        "patient__last_name", "patient__phone",
    ]
    ordering_fields = ["started_at"]

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            Prefetch(
                "tickets",
                queryset=QueueTicket.objects.filter(status__in=OPEN_STATUSES).order_by("-created_at"),
                to_attr="open_tickets",
            )
        )

    @transaction.atomic
    def perform_create(self, serializer):
        visit = serializer.save(registered_by=self.request.user)
        if visit.visit_type == Visit.VisitType.EMERGENCY:
            QueueManager.hand_over(visit, Dept.CONSULTATION, Visit.Status.CONSULTATION, Prio.EMERGENCY)
        else:
            QueueManager.hand_over(visit, Dept.TRIAGE, Visit.Status.TRIAGE)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        visit = self.get_object()
        QueueManager.hand_over(visit, None, Visit.Status.CANCELLED)
        return Response(self.get_serializer(visit).data)