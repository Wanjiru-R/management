from django.shortcuts import render

# Create your views here.
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import ScheduledSMS, SMSLog, SMSTemplate
from .phone import normalize_phone
from .serializers import (
    ScheduledSMSSerializer, SendSMSSerializer, SMSLogSerializer, SMSTemplateSerializer,
)


class _Safe(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def render_template(body, **context):
    return body.format_map(_Safe(**context))


class SMSTemplateViewSet(viewsets.ModelViewSet):
    queryset = SMSTemplate.objects.all()
    serializer_class = SMSTemplateSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ["is_active"]
    search_fields = ["code", "name"]


class SMSLogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Read-only history. POST /send/ queues a message; delivery is done by the SMS
    provider worker, which picks up rows with status 'pending'."""

    queryset = SMSLog.objects.select_related("patient", "visit")
    serializer_class = SMSLogSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "patient", "visit", "template"]
    search_fields = ["recipient", "message", "patient__first_name", "patient__last_name"]

    @action(detail=False, methods=["post"])
    def send(self, request):
        s = SendSMSSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        visit, template = s.validated_data["visit"], s.validated_data["template"]
        patient = visit.patient
        try:
            phone = normalize_phone(patient.phone)
        except ValueError:
            raise ValidationError("The patient's phone number is not a valid Kenyan number.")
        ctx = {
            "patient_name": patient.full_name, "first_name": patient.first_name,
            "visit_number": visit.visit_number, **s.validated_data.get("context", {}),
        }
        log = SMSLog.objects.create(
            patient=patient, visit=visit, template=template, recipient=phone,
            message=render_template(template.body, **ctx), triggered_by=request.user,
        )
        return Response(SMSLogSerializer(log).data, status=status.HTTP_201_CREATED)


class ScheduledSMSViewSet(viewsets.ModelViewSet):
    queryset = ScheduledSMS.objects.select_related("patient", "template")
    serializer_class = ScheduledSMSSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["status", "patient"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        item = self.get_object()
        if item.status != ScheduledSMS.Status.SCHEDULED:
            raise ValidationError("Only scheduled messages can be cancelled.")
        item.status = ScheduledSMS.Status.CANCELLED
        item.save()
        return Response(self.get_serializer(item).data)