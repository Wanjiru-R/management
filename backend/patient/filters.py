import django_filters

from .models import Patient, Visit


class PatientFilter(django_filters.FilterSet):
    registered_after = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    registered_before = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = Patient
        fields = ["sex", "payment_type", "county"]


class VisitFilter(django_filters.FilterSet):
    date = django_filters.DateFilter(field_name="started_at", lookup_expr="date")
    patient_number = django_filters.CharFilter(field_name="patient__patient_number")

    class Meta:
        model = Visit
        fields = ["status", "visit_type", "patient"]