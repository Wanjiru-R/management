from django.shortcuts import render

# Create your views here.
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import IsAdmin, role_required
#from queueing import services as queue_services
#from queueing.models import QueueTicket

from .filters import PatientFilter, VisitFilter
from .models import Patient, Visit
# from .serializers import (
#     OPEN_TICKET_STATUSES,
#     PatientListSerializer,
#     PatientSerializer,
#     VisitSerializer,
# )

R = User.Role
CanRegister = role_required(R.RECEPTIONIST, R.NURSE)   # admin is always allowed


class PatientViewSet(viewsets.ModelViewSet):
    """
    list / retrieve : any logged-in staff
    create / update : receptionist, nurse (and admin)
    destroy         : admin only (soft delete)
    """

    queryset = Patient.objects.all()
    filterset_class = PatientFilter
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ["first_name", "last_name", "other_names", "patient_number", "phone", "national_id"]
    ordering_fields = ["created_at", "last_name", "first_name"]

    def get_serializer_class(self):
        return PatientListSerializer if self.action == "list" else PatientSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "visits"):
            return [IsAuthenticated()]
        if self.action == "destroy":
            return [IsAdmin()]
        return [CanRegister()]

    def perform_create(self, serializer):
        serializer.save(registered_by=self.request.user)

    @action(detail=True, methods=["get"])
    def visits(self, request, pk=None):
        """A patient's visit history, newest first."""
        qs = self.get_object().visits.select_related("patient")
        page = self.paginate_queryset(qs)
        serializer = VisitSerializer(page if page is not None else qs, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)


class VisitViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Registering a visit puts the patient in the triage queue automatically.
    Emergency visits join the queue at emergency priority.
    """

   # serializer_class = VisitSerializer
    filterset_class = VisitFilter
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ["visit_number", "patient__first_name", "patient__last_name", "patient__patient_number"]
    ordering_fields = ["started_at"]

    def get_queryset(self):
        return Visit.objects.select_related("patient").prefetch_related(
            Prefetch(
                "tickets",
                queryset=QueueTicket.objects.filter(status__in=OPEN_TICKET_STATUSES).order_by("-created_at"),
                to_attr="open_tickets",
            )
        )

    def get_permissions(self):
        if self.action in ("create", "cancel"):
            return [CanRegister()]
        return [IsAuthenticated()]

    @transaction.atomic
    def perform_create(self, serializer):
        visit = serializer.save(registered_by=self.request.user)
        priority = (
            QueueTicket.Priority.EMERGENCY
            if visit.visit_type == Visit.VisitType.EMERGENCY
            else QueueTicket.Priority.NORMAL
        )
        queue_services.issue_ticket(visit, QueueTicket.Department.TRIAGE, priority)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        visit = self.get_object()
        if visit.status in (Visit.Status.COMPLETED, Visit.Status.CANCELLED):
            return Response({"detail": "This visit is already closed."}, status=status.HTTP_400_BAD_REQUEST)
        visit.tickets.filter(status__in=OPEN_TICKET_STATUSES).update(
            status=QueueTicket.Status.CANCELLED, updated_at=timezone.now()
        )
        visit.status = Visit.Status.CANCELLED
        visit.closed_at = timezone.now()
        visit.save(update_fields=["status", "closed_at", "updated_at"])
        return Response(self.get_serializer(visit).data)