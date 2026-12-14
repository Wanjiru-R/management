from datetime import date

from rest_framework import serializers

# from notifications.services import normalize_phone
# from queueing.models import QueueTicket

from .models import Patient, Visit

# OPEN_TICKET_STATUSES = [
#     QueueTicket.Status.WAITING,
#     QueueTicket.Status.CALLED,
#     QueueTicket.Status.IN_SERVICE,
# ]


def _clean_phone(value):
    try:
        return normalize_phone(value)
    except ValueError:
        raise serializers.ValidationError("Enter a valid Kenyan phone number, e.g. 0712345678.")


class PatientListSerializer(serializers.ModelSerializer):
    """Light version for tables and search results."""

    full_name = serializers.CharField(read_only=True)
    age = serializers.IntegerField(read_only=True)

    class Meta:
        model = Patient
        fields = [
            "id", "patient_number", "full_name", "age", "sex",
            "phone", "payment_type", "created_at",
        ]


class PatientSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    age = serializers.IntegerField(read_only=True)
    open_visit = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        exclude = ["deleted_at"]
        read_only_fields = [
            "id", "patient_number", "registered_by",
            "created_at", "updated_at", "created_by", "updated_by",
        ]

    def get_open_visit(self, obj):
        visit = (
            obj.visits.exclude(status__in=[Visit.Status.COMPLETED, Visit.Status.CANCELLED])
            .order_by("-started_at").first()
        )
        if not visit:
            return None
        return {"id": visit.id, "visit_number": visit.visit_number, "status": visit.status}

    def validate_date_of_birth(self, value):
        if value > date.today():
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        return value

    def validate_phone(self, value):
        return _clean_phone(value)

    def validate_next_of_kin_phone(self, value):
        return _clean_phone(value) if value else value

    def validate_national_id(self, value):
        # Blank must be NULL, otherwise two patients without an ID collide on the unique column
        return (value.strip() or None) if value else None

    def validate(self, attrs):
        if attrs.get("payment_type", getattr(self.instance, "payment_type", None)) in (
            Patient.PaymentType.SHA, Patient.PaymentType.PRIVATE
        ):
            number = attrs.get(
                "insurance_member_number", getattr(self.instance, "insurance_member_number", "")
            )
            if not number:
                raise serializers.ValidationError(
                    {"insurance_member_number": "Required for SHA and private insurance patients."}
                )
        return attrs


class VisitSerializer(serializers.ModelSerializer):
    patient_summary = PatientListSerializer(source="patient", read_only=True)
    current_ticket = serializers.SerializerMethodField()

    class Meta:
        model = Visit
        fields = [
            "id", "visit_number", "patient", "patient_summary", "visit_type", "status",
            "payment_type", "reason", "started_at", "closed_at", "current_ticket",
        ]
        read_only_fields = [
            "id", "visit_number", "status", "payment_type", "started_at", "closed_at",
        ]

    def get_current_ticket(self, obj):
        tickets = getattr(obj, "open_tickets", None)
        if tickets is None:
            tickets = list(obj.tickets.filter(status__in=OPEN_TICKET_STATUSES).order_by("-created_at"))
        if not tickets:
            return None
        t = tickets[0]
        return {"ticket_code": t.ticket_code, "department": t.department, "status": t.status}

    def validate_patient(self, patient):
        if self.instance is None and patient.visits.exclude(
            status__in=[Visit.Status.COMPLETED, Visit.Status.CANCELLED]
        ).exists():
            raise serializers.ValidationError("This patient already has an open visit.")
        return patient