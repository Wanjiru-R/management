from rest_framework.routers import DefaultRouter

from .views import TriageAssessmentViewSet, VitalsViewSet

router = DefaultRouter()
router.register("triage/vitals", VitalsViewSet, basename="vitals")
router.register("triage/assessments", TriageAssessmentViewSet, basename="triage-assessment")

urlpatterns = router.urls