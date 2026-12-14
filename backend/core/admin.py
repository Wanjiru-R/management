from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import NumberSequence


# class BaseModelAdmin(admin.ModelAdmin):
#     """Inherit from this for every MediFlow model: shows soft-deleted rows,
#     adds a Restore action, and locks the audit fields."""

#     readonly_fields = ("created_at", "updated_at", "deleted_at", "created_by", "updated_by")
#     actions = ["restore_selected"]

#     def get_queryset(self, request):
#         qs = self.model.all_objects.all()
#         ordering = self.get_ordering(request)
#         return qs.order_by(*ordering) if ordering else qs

#     @admin.action(description="Restore selected (undo delete)")
#     def restore_selected(self, request, queryset):
#         count = queryset.update(deleted_at=None)
#         self.message_user(request, f"Restored {count} record(s).")


@admin.register(NumberSequence)
class NumberSequenceAdmin(admin.ModelAdmin):
    list_display = ["name", "last_value"]
    search_fields = ["name"]