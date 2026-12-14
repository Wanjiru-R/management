from django.contrib import admin

# Register your models here.
from django.contrib import admin

from core.admin import BaseModelAdmin

from .models import (
    Consultation, Diagnosis, LabRequest, LabTest, Prescription, PrescriptionItem, Referral,
)


class DiagnosisInline(admin.TabularInline):
    model = Diagnosis
    extra = 0


class ReferralInline(admin.TabularInline):
    model = Referral
    extra = 0


class LabRequestInline(admin.TabularInline):
    model = LabRequest
    extra = 0
    raw_id_fields = ("performed_by",)


@admin.register(Consultation)
class ConsultationAdmin(BaseModelAdmin):
    list_display = ("visit", "doctor", "status", "started_at", "completed_at")
    list_filter = ("status",)
    search_fields = ("visit__visit_number", "visit__patient__first_name", "visit__patient__last_name")
    raw_id_fields = ("visit", "doctor")
    inlines = [DiagnosisInline, LabRequestInline, ReferralInline]


class PrescriptionItemInline(admin.TabularInline):
    model = PrescriptionItem
    extra = 0
    raw_id_fields = ("drug",)


@admin.register(Prescription)
class PrescriptionAdmin(BaseModelAdmin):
    list_display = ("id", "consultation", "status", "created_at")
    list_filter = ("status",)
    raw_id_fields = ("consultation",)
    inlines = [PrescriptionItemInline]


@admin.register(LabTest)
class LabTestAdmin(BaseModelAdmin):
    list_display = ("code", "name", "specimen", "price", "is_active")
    list_filter = ("is_active", "specimen")
    search_fields = ("code", "name")


@admin.register(LabRequest)
class LabRequestAdmin(BaseModelAdmin):
    list_display = ("consultation", "test", "status", "urgent", "resulted_at")
    list_filter = ("status", "urgent")
    raw_id_fields = ("consultation", "performed_by")