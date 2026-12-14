from django.shortcuts import render

# Create your views here.
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import services
from .serializers import DateRangeSerializer, DiagnosesQuerySerializer


def _count(data):
    """Row count to store in the ReportRun log."""
    if isinstance(data, list):
        return len(data)
    return sum(len(v) for v in data.values() if isinstance(v, list))


class ReportViewSet(viewsets.ViewSet):
    """Every report call is recorded in ReportRun (who ran it, with which parameters)."""

    def _params(self, request, serializer_class=DateRangeSerializer):
        s = serializer_class(data=request.query_params)
        s.is_valid(raise_exception=True)
        return s.validated_data

    def _respond(self, request, name, data, params=None):
        clean = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in (params or {}).items()}
        services.log_run(name, clean, request.user, _count(data))
        return Response(data)

    def list(self, request):
        base = request.build_absolute_uri().rstrip("/")
        return Response({
            "reports": {
                "revenue": f"{base}/revenue/?start=&end=",
                "registrations": f"{base}/registrations/?start=&end=",
                "diagnoses": f"{base}/diagnoses/?start=&end=&limit=10",
                "stock": f"{base}/stock/",
                "queue_performance": f"{base}/queue-performance/?start=&end=",
                "outstanding_invoices": f"{base}/outstanding-invoices/",
            }
        })

    @action(detail=False, methods=["get"])
    def revenue(self, request):
        p = self._params(request)
        return self._respond(request, "revenue", services.revenue_report(p["start"], p["end"]), p)

    @action(detail=False, methods=["get"])
    def registrations(self, request):
        p = self._params(request)
        return self._respond(request, "registrations", services.registrations_report(p["start"], p["end"]), p)

    @action(detail=False, methods=["get"])
    def diagnoses(self, request):
        p = self._params(request, DiagnosesQuerySerializer)
        data = services.diagnoses_report(p["start"], p["end"], p["limit"])
        return self._respond(request, "diagnoses", data, p)

    @action(detail=False, methods=["get"])
    def stock(self, request):
        return self._respond(request, "stock", services.stock_report())

    @action(detail=False, methods=["get"], url_path="queue-performance")
    def queue_performance(self, request):
        p = self._params(request)
        data = services.queue_performance_report(p["start"], p["end"])
        return self._respond(request, "queue_performance", data, p)

    @action(detail=False, methods=["get"], url_path="outstanding-invoices")
    def outstanding_invoices(self, request):
        return self._respond(request, "outstanding_invoices", services.outstanding_invoices_report())