from rest_framework import serializers

from patient.models import Visit

from .models import ScheduledSMS, SMSLog, SMSTemplate


class SMSTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SMSTemplate
        fields = ["id", "code", "name", "body", "is_active"]


class SMSLogSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)

    class Meta:
        model = SMSLog
        fields = [
            "id", "patient", "patient_name", "visit", "template", "recipient", "message",
            "status", "provider_message_id", "provider_status", "cost", "error", "attempts",
            "sent_at", "delivered_at", "triggered_by", "created_at",
        ]
        read_only_fields = fields


class SendSMSSerializer(serializers.Serializer):
    visit = serializers.PrimaryKeyRelatedField(queryset=Visit.objects.select_related("patient"))
    template = serializers.SlugRelatedField(
        slug_field="code", queryset=SMSTemplate.objects.filter(is_active=True)
    )
    context = serializers.DictField(child=serializers.CharField(), required=False)


class ScheduledSMSSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)

    class Meta:
        model = ScheduledSMS
        fields = [
            "id", "patient", "patient_name", "template", "context", "send_at",
            "status", "sms_log", "created_at",
        ]
        read_only_fields = ["id", "status", "sms_log", "created_at"]

    def validate_send_at(self, value):
        from django.utils import timezone
        if self.instance is None and value <= timezone.now():
            raise serializers.ValidationError("Schedule a time in the future.")
        return value