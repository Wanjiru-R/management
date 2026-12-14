from django.contrib import admin

# Register your models here.
from django.contrib import admin

from core.admin import BaseModelAdmin

from .models import Dispensing, DispensingItem, Drug, StockBatch, StockMovement


@admin.register(Drug)
class DrugAdmin(BaseModelAdmin):
    list_display = ("generic_name", "brand_name", "strength", "form", "unit_price", "reorder_level", "stock_quantity", "is_active")
    list_filter = ("form", "category", "is_active", "prescription_only")
    search_fields = ("generic_name", "brand_name")


@admin.register(StockBatch)
class StockBatchAdmin(BaseModelAdmin):
    list_display = ("drug", "batch_number", "expiry_date", "quantity_received", "quantity_remaining", "supplier")
    list_filter = ("expiry_date", "supplier")
    search_fields = ("batch_number", "drug__generic_name")
    raw_id_fields = ("drug", "received_by")


@admin.register(StockMovement)
class StockMovementAdmin(BaseModelAdmin):
    """Append-only ledger: view only."""
    list_display = ("created_at", "batch", "movement_type", "quantity", "reference", "performed_by")
    list_filter = ("movement_type",)
    search_fields = ("reference", "batch__batch_number", "batch__drug__generic_name")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class DispensingItemInline(admin.TabularInline):
    model = DispensingItem
    extra = 0
    raw_id_fields = ("prescription_item", "drug", "batch")


@admin.register(Dispensing)
class DispensingAdmin(BaseModelAdmin):
    list_display = ("visit", "status", "dispensed_by", "dispensed_at", "created_at")
    list_filter = ("status",)
    search_fields = ("visit__visit_number", "visit__patient__last_name")
    raw_id_fields = ("visit", "dispensed_by")
    inlines = [DispensingItemInline]