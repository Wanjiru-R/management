from datetime import timedelta

from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Drug, StockBatch


def low_stock_drugs():
    """Active drugs whose unexpired stock is at or below the reorder level."""
    today = timezone.localdate()
    return (
        Drug.objects.filter(is_active=True)
        .annotate(stock=Coalesce(Sum(
            "batches__quantity_remaining",
            filter=Q(batches__expiry_date__gt=today, batches__deleted_at__isnull=True),
        ), 0))
        .filter(stock__lte=F("reorder_level"))
    )


def expiring_batches(days=90):
    """Batches with stock left that expire within `days` (not yet expired)."""
    today = timezone.localdate()
    return StockBatch.objects.filter(
        quantity_remaining__gt=0,
        expiry_date__gt=today,
        expiry_date__lte=today + timedelta(days=days),
    )