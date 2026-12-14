from django.db import transaction
from rest_framework import serializers

from patient.models import Visit

from .models import (
    Consultation, Diagnosis, LabRequest, LabTest, Prescription, PrescriptionItem, Referral,
)


class _ChildSerializer(serializers.ModelSerializer):
    """New clinical entries are only allowed while the consultation is open."""

    def validate_consultation(self, consultation):
        if self.instance is None and consultation.status != Consultation.Status.IN_PROGRESS:
            raise serializers.ValidationError("This consultation is already completed.")
        return consultation


class DiagnosisSerializer(_ChildSerializer):
    class Meta:
        model = Diagnosis
        fields = ["id", "consultation", "icd10_code", "description", "kind"]


class PrescriptionItemSerializer(serializers.ModelSerializer):
    drug_name = serializers.SerializerMethodField()
    quantity_dispensed = serializers.IntegerField(read_only=True)
    quantity_outstanding = serializers.IntegerField(read_only=True)

    class Meta:
        model = PrescriptionItem
        fields = [
            "id", "drug", "drug_name", "dose", "frequency", "duration_days", "quantity",
            "instructions", "quantity_dispensed", "quantity_outstanding",
        ]

    def get_drug_name(self, obj):
        return str(obj.drug)

    def validate_drug(self, drug):
        if not drug.is_active:
            raise serializers.ValidationError("This drug is not active in the formulary.")
        return drug


class PrescriptionSerializer(_ChildSerializer):
    items = PrescriptionItemSerializer(many=True, allow_empty=False)

    class Meta:
        model = Prescription
        fields = ["id", "consultation", "status", "notes", "items", "created_at"]
        read_only_fields = ["id", "status", "created_at"]

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items")
        prescription = Prescription.objects.create(**validated_data)
        for item in items:
            PrescriptionItem.objects.create(prescription=prescription, **item)
        return prescription

    def update(self, instance, validated_data):
        validated_data.pop("items", None)  # items are fixed once written
        validated_data.pop("consultation", None)
        return super().update(instance, validated_data)


class LabTestSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabTest
        fields = ["id", "code", "name", "specimen", "price", "is_active"]


class LabRequestSerializer(_ChildSerializer):
    test_name = serializers.CharField(source="test.name", read_only=True)

    class Meta:
        model = LabRequest
        fields = [
            "id", "consultation", "test", "test_name", "status", "urgent", "clinical_notes",
            "result", "performed_by", "resulted_at", "created_at",
        ]
        read_only_fields = ["id", "status", "result", "performed_by", "resulted_at", "created_at"]

    def validate_test(self, test):
        if not test.is_active:
            raise serializers.ValidationError("This test is not available.")
        return test


class LabResultSerializer(serializers.Serializer):
    result = serializers.CharField()


class ReferralSerializer(_ChildSerializer):
    class Meta:
        model = Referral
        fields = ["id", "consultation", "facility", "specialty", "reason", "urgent"]


class ConsultationSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="visit.patient.full_name", read_only=True)
    visit_number = serializers.CharField(source="visit.visit_number", read_only=True)
    diagnoses = DiagnosisSerializer(many=True, read_only=True)
    prescriptions = PrescriptionSerializer(many=True, read_only=True)
    lab_requests = LabRequestSerializer(many=True, read_only=True)
    referrals = ReferralSerializer(many=True, read_only=True)

    class Meta:
        model = Consultation
        fields = [
            "id", "visit", "visit_number", "patient_name", "doctor", "status",
            "presenting_complaint", "history", "examination", "assessment", "plan",
            "follow_up_date", "started_at", "completed_at",
            "diagnoses", "prescriptions", "lab_requests", "referrals",
        ]
        read_only_fields = ["id", "doctor", "status", "started_at", "completed_at"]

    def validate_visit(self, visit):
        if self.instance is not None:
            if visit != self.instance.visit:
                raise serializers.ValidationError("The visit cannot be changed.")
            return visit
        if visit.status != Visit.Status.CONSULTATION:
            raise serializers.ValidationError("This visit is not waiting for consultation.")
        if Consultation.objects.filter(visit=visit, status=Consultation.Status.IN_PROGRESS).exists():
            raise serializers.ValidationError("A consultation is already in progress for this visit.")
        return visit