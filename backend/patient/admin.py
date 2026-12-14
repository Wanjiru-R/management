from django.contrib import admin

# Register your models here.
from django.contrib import admin

from core.admin import BaseModelAdmin

from .models import Patient, Visit


class VisitInline(admin.TabularInline):
    model = Visit
    fk_name = "patient"
    extra = 0
    can_delete = False
    fields = ("visit_number", "visit_type", "status", "started_at", "closed_at")
    readonly_fields = fields
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Patient)
class PatientAdmin(BaseModelAdmin):
    list_display = ("patient_number", "full_name", "age", "sex", "phone", "payment_type", "created_at")
    list_filter = ("sex", "payment_type", "county")
    search_fields = ("patient_number", "first_name", "last_name", "phone", "national_id")
    readonly_fields = ("patient_number",)
    inlines = [VisitInline]


@admin.register(Visit)
class VisitAdmin(BaseModelAdmin):
    list_display = ("visit_number", "patient", "visit_type", "status", "payment_type", "started_at", "closed_at")
    list_filter = ("status", "visit_type", "payment_type")
    search_fields = ("visit_number", "patient__patient_number", "patient__first_name", "patient__last_name")
    readonly_fields = ("visit_number",)
    raw_id_fields = ("patient", "registered_by")