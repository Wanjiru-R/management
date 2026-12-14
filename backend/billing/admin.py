from django.contrib import admin

# Register your models here.
from django.contrib import admin

from core.admin import BaseModelAdmin

from .models import Invoice, InvoiceItem, Payment, Service


@admin.register(Service)
class ServiceAdmin(BaseModelAdmin):
    list_display = ("code", "name", "category", "price", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("code", "name")


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0
    can_delete = False
    fields = ("kind", "description", "quantity", "unit_price", "total")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    can_delete = False
    fields = ("method", "amount", "status", "receipt_number", "paid_at")
    readonly_fields = fields
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(BaseModelAdmin):
    list_display = ("invoice_number", "visit", "status", "payer_type", "total", "amount_paid", "created_at")
    list_filter = ("status", "payer_type")
    search_fields = ("invoice_number", "visit__visit_number", "visit__patient__last_name")
    readonly_fields = ("invoice_number", "visit", "status", "payer_type", "subtotal", "discount", "total", "amount_paid")
    inlines = [InvoiceItemInline, PaymentInline]

    def has_add_permission(self, request):
        return False


@admin.register(Payment)
class PaymentAdmin(BaseModelAdmin):
    list_display = ("receipt_number", "invoice", "method", "amount", "status", "paid_at")
    list_filter = ("method", "status")
    search_fields = ("receipt_number", "mpesa_receipt", "mpesa_phone", "invoice__invoice_number")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False