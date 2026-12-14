from django.shortcuts import render

# Create your views here.
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services


class DashboardSummaryView(APIView):
    """Everything the dashboard page needs in one request."""

    def get(self, request):
        return Response(services.summary())