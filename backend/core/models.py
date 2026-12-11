from django.db import models

# Create your models here.
import uuid

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from .audit import get_current_user


class SoftDeleteQuerySet(models.QuerySet):
    def delete(self):
        return self.update(deleted_at=timezone.now())


class SoftDeleteManager(models.Manager):
    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db).filter(
            deleted_at__isnull=True
        )


class BaseModel(models.Model):
    """UUID pk, timestamps and soft delete for every MediFlow model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    # Filled automatically from the logged-in user (see save below)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+",
    )

    objects = SoftDeleteManager()      # hides soft-deleted rows
    all_objects = SoftDeleteQuerySet.as_manager()   # includes them (admin, audits)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        user = get_current_user()
        if user is not None and getattr(user, "is_authenticated", False):
            if self._state.adding and self.created_by_id is None:
                self.created_by_id = user.pk
            self.updated_by_id = user.pk
            fields = kwargs.get("update_fields")
            if fields is not None:
                kwargs["update_fields"] = {*fields, "updated_by"}
        super().save(*args, **kwargs)

    def delete(self, using=None, keep_parents=False):
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"])  # updated_by records who deleted

    def restore(self):
        self.deleted_at = None
        self.save(update_fields=["deleted_at", "updated_at"])

    def hard_delete(self):
        """Permanent removal. Keep for legal erasure requests, not routine use."""
        super().delete()


class NumberSequence(models.Model):
    """Race-safe counters for patient numbers, visit numbers, queue tickets."""

    name = models.CharField(max_length=100, unique=True)
    last_value = models.PositiveIntegerField(default=0)

    @classmethod
    def next(cls, name: str) -> int:
        with transaction.atomic():
            seq, _ = cls.objects.select_for_update().get_or_create(name=name)
            seq.last_value += 1
            seq.save(update_fields=["last_value"])
            return seq.last_value