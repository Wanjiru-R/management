from django.contrib import admin

# Register your models here.
from django.contrib import admin

from core.admin import BaseModelAdmin

from .models import TriageAssessment, Vitals


@admin.register(Vitals)
class VitalsAdmin(BaseModelAdmin):
    list_display = ("visit", "recorded_at", "systolic", "diastolic", "pulse", "temperature_c", "spo2")
    search_fields = ("visit__visit_number", "visit__patient__last_name")
    raw_id_fields = ("visit", "recorded_by")


@admin.register(TriageAssessment)
class TriageAssessmentAdmin(BaseModelAdmin):
    list_display = ("visit", "category", "nurse", "assessed_at")
    list_filter = ("category",)
    search_fields = ("visit__visit_number", "visit__patient__last_name", "chief_complaint")
    raw_id_fields = ("visit", "nurse", "vitals")