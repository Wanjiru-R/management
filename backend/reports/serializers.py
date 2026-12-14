from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers


class DateRangeSerializer(serializers.Serializer):
    """?start=YYYY-MM-DD&end=YYYY-MM-DD. Defaults to the last 30 days."""

    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)

    def validate(self, attrs):
        end = attrs.get("end") or timezone.localdate()
        start = attrs.get("start") or end - timedelta(days=29)
        if start > end:
            raise serializers.ValidationError("start must not be after end.")
        if (end - start).days > 366:
            raise serializers.ValidationError("The range cannot be longer than one year.")
        attrs["start"], attrs["end"] = start, end
        return attrs


class DiagnosesQuerySerializer(DateRangeSerializer):
    limit = serializers.IntegerField(min_value=1, max_value=50, default=10)