from django.contrib import admin

# Register your models here.
from django.contrib import admin

from core.admin import BaseModelAdmin

from .models import QueueTicket


@admin.register(QueueTicket)
class QueueTicketAdmin(BaseModelAdmin):
    list_display = ("ticket_code", "visit", "department", "status", "priority", "queue_date", "room", "called_at")
    list_filter = ("department", "status", "priority", "queue_date")
    search_fields = ("ticket_code", "visit__visit_number", "visit__patient__first_name", "visit__patient__last_name")
    raw_id_fields = ("visit", "called_by")