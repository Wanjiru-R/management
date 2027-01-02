from django.shortcuts import render

from rest_framework.response import Response
from rest_framework.views import APIView

from . import services


class DashboardSummaryView(APIView):

    def get(self, request):
        return Response(services.summary())
