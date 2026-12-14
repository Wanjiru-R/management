from rest_framework import serializers

from patient.models import Visit

from .models import TriageAssessment, Vitals

VITAL_FIELDS = [
    "systolic", "diastolic", "pulse", "respiratory_rate", "temperature_c",
    "spo2", "weight_kg", "height_cm", "blood_glucose", "pain_score",
]


def _check_vitals(attrs, creating=True):
    if creating and not any(attrs.get(f) is not None for f in VITAL_FIELDS):
        raise serializers.ValidationError("Record at least one measurement.")
    s, d = attrs.get("systolic"), attrs.get("diastolic")
    if s is not None and d is not None and s <= d:
        raise serializers.ValidationError("Systolic pressure must be higher than diastolic.")


class VitalsInputSerializer(serializers.ModelSerializer):
    """Measurements only; used nested inside a triage submission."""

    class Meta:
        model = Vitals
        fields = VITAL_FIELDS

    def validate(self, attrs):
        _check_vitals(attrs)
        return attrs


class VitalsSerializer(serializers.ModelSerializer):
    bmi = serializers.FloatField(read_only=True)
    alerts = serializers.SerializerMethodField()

    class Meta:
        model = Vitals
        fields = ["id", "visit", "recorded_by", "recorded_at", *VITAL_FIELDS, "bmi", "alerts"]
        read_only_fields = ["id", "recorded_by"]

    def get_alerts(self, obj):
        return obj.alerts()

    def validate_visit(self, visit):
        if self.instance is None and visit.status in (Visit.Status.COMPLETED, Visit.Status.CANCELLED):
            raise serializers.ValidationError("This visit is closed.")
        return visit

    def validate(self, attrs):
        _check_vitals(attrs, creating=self.instance is None)
        return attrs


class TriageAssessmentSerializer(serializers.ModelSerializer):
    vitals_detail = VitalsSerializer(source="vitals", read_only=True)
    patient_name = serializers.CharField(source="visit.patient.full_name", read_only=True)

    class Meta:
        model = TriageAssessment
        fields = [
            "id", "visit", "patient_name", "nurse", "vitals", "vitals_detail",
            "chief_complaint", "category", "notes", "assessed_at",
        ]
        read_only_fields = fields


class TriageSubmitSerializer(serializers.Serializer):
    visit = serializers.PrimaryKeyRelatedField(queryset=Visit.objects.all())
    vitals = VitalsInputSerializer(required=False)
    chief_complaint = serializers.CharField()
    category = serializers.ChoiceField(choices=TriageAssessment.Category.choices)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_visit(self, visit):
        if visit.status != Visit.Status.TRIAGE:
            raise serializers.ValidationError("This visit is not waiting for triage.")
        return visit