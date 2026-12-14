from rest_framework import serializers

from patient.models import Visit

from .models import QueueTicket
from .queue_manager import QueueManager


class QueueTicketSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="visit.patient.full_name", read_only=True)
    patient_number = serializers.CharField(source="visit.patient.patient_number", read_only=True)
    visit_number = serializers.CharField(source="visit.visit_number", read_only=True)
    department_display = serializers.CharField(source="get_department_display", read_only=True)
    position = serializers.SerializerMethodField()

    class Meta:
        model = QueueTicket
        fields = [
            "id", "visit", "visit_number", "patient_name", "patient_number",
            "department", "department_display", "queue_date", "number", "ticket_code",
            "priority", "status", "position", "room", "called_by", "called_at",
            "started_at", "completed_at", "notes",
        ]
        read_only_fields = fields

    def get_position(self, obj):
        return QueueManager.position_of(obj)


class EnqueueSerializer(serializers.Serializer):
    visit = serializers.PrimaryKeyRelatedField(queryset=Visit.objects.all())
    department = serializers.ChoiceField(choices=QueueTicket.Department.choices)
    priority = serializers.ChoiceField(
        choices=QueueTicket.Priority.choices, default=QueueTicket.Priority.NORMAL
    )

    def validate_visit(self, visit):
        if visit.status in (Visit.Status.COMPLETED, Visit.Status.CANCELLED):
            raise serializers.ValidationError("This visit is closed.")
        return visit

    def validate(self, attrs):
        if QueueTicket.objects.filter(
            visit=attrs["visit"], department=attrs["department"],
            status__in=[QueueTicket.Status.WAITING, QueueTicket.Status.CALLED,
                        QueueTicket.Status.IN_SERVICE],
        ).exists():
            raise serializers.ValidationError("The patient already has an open ticket in that department.")
        return attrs


class CallNextSerializer(serializers.Serializer):
    department = serializers.ChoiceField(choices=QueueTicket.Department.choices)
    room = serializers.CharField(required=False, allow_blank=True, max_length=30)


class TransferSerializer(serializers.Serializer):
    department = serializers.ChoiceField(choices=QueueTicket.Department.choices)


class PrioritySerializer(serializers.Serializer):
    priority = serializers.ChoiceField(choices=QueueTicket.Priority.choices)