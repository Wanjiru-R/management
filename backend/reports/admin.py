from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import ReportRun


@admin.register(ReportRun)
class ReportRunAdmin(admin.ModelAdmin):
    list_display = ("report_type", "generated_by", "row_count", "export_format")
    list_filter = ("report_type", "export_format")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False