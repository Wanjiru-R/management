from django.shortcuts import render

# Create your views here.
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import QueueTicket
from .queue_manager import QueueManager
from .serializers import (
    CallNextSerializer, EnqueueSerializer, PrioritySerializer,
    QueueTicketSerializer, TransferSerializer,
)


class QueueTicketViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Lists default to today's tickets; pass ?queue_date=YYYY-MM-DD for another day.

    Completing a ticket here only closes the ticket. Moving the *visit* to its next
    department happens in the triage, consultation, pharmacy and billing endpoints."""

    queryset = QueueTicket.objects.select_related("visit__patient")
    serializer_class = QueueTicketSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["department", "status", "priority", "queue_date", "visit"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list" and "queue_date" not in self.request.query_params:
            qs = qs.filter(queue_date=timezone.localdate())
        return qs

    def create(self, request):
        s = EnqueueSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        ticket = QueueManager.enqueue(**s.validated_data)
        return Response(self.get_serializer(ticket).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="call-next")
    def call_next(self, request):
        s = CallNextSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        ticket = QueueManager.call_next(
            s.validated_data["department"], request.user, s.validated_data.get("room", "")
        )
        if ticket is None:
            return Response({"detail": "Nobody is waiting."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(ticket).data)

    @action(detail=False, methods=["get"])
    def board(self, request):
        """Data for the waiting-room display."""
        today = timezone.localdate()
        out = {}
        for dept, label in QueueTicket.Department.choices:
            qs = QueueTicket.objects.filter(department=dept, queue_date=today)
            serving = qs.filter(
                status__in=[QueueTicket.Status.CALLED, QueueTicket.Status.IN_SERVICE]
            ).values("ticket_code", "room", "status")
            waiting = qs.filter(status=QueueTicket.Status.WAITING)
            out[dept] = {
                "label": label,
                "now_serving": list(serving),
                "waiting_count": waiting.count(),
                "next_up": list(waiting.order_by("-priority", "created_at").values_list("ticket_code", flat=True)[:5]),
            }
        return Response(out)

    def _act(self, request, name):
        ticket = self.get_object()
        QueueManager.act(ticket, name, request.user)
        return Response(self.get_serializer(ticket).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._act(request, "start")

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._act(request, "complete")

    @action(detail=True, methods=["post"])
    def skip(self, request, pk=None):
        return self._act(request, "skip")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._act(request, "cancel")

    @action(detail=True, methods=["post"], url_path="set-priority")
    def set_priority(self, request, pk=None):
        ticket = self.get_object()
        s = PrioritySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        QueueManager.set_priority(ticket, s.validated_data["priority"])
        return Response(self.get_serializer(ticket).data)

    @action(detail=True, methods=["post"])
    def transfer(self, request, pk=None):
        ticket = self.get_object()
        s = TransferSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        new = QueueManager.transfer(ticket, s.validated_data["department"])
        return Response(self.get_serializer(new).data, status=status.HTTP_201_CREATED)