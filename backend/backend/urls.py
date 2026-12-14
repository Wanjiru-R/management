from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("patient.urls")),
    path("api/", include("Queue.urls")),
    path("api/", include("Triage.urls")),
    path("api/", include("consultation.urls")),
    path("api/", include("pharmacy.urls")),
    path("api/", include("billing.urls")),
    path("api/", include("notifications.urls")),
    path("api/dashboard/", include("dashboard.urls")),
    path("api/", include("reports.urls")),
]