from django.contrib import admin

# Register your models here.
from django.contrib import admin

from core.admin import BaseModelAdmin

from .models import ScheduledSMS, SMSLog, SMSTemplate


@admin.register(SMSTemplate)
class SMSTemplateAdmin(BaseModelAdmin):
    list_display = ("code", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name", "body")


@admin.register(SMSLog)
class SMSLogAdmin(BaseModelAdmin):
    list_display = ("created_at", "recipient", "status", "patient", "visit", "attempts", "sent_at")
    list_filter = ("status",)
    search_fields = ("recipient", "message", "patient__first_name", "patient__last_name")
    raw_id_fields = ("patient", "visit", "template", "triggered_by")


@admin.register(ScheduledSMS)
class ScheduledSMSAdmin(BaseModelAdmin):
    list_display = ("patient", "template", "send_at", "status")
    list_filter = ("status",)
    raw_id_fields = ("patient", "template", "sms_log")