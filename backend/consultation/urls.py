from rest_framework.routers import DefaultRouter

from .views import (
    ConsultationViewSet, DiagnosisViewSet, LabRequestViewSet, LabTestViewSet,
    PrescriptionViewSet, ReferralViewSet,
)

router = DefaultRouter()
router.register("consultations", ConsultationViewSet, basename="consultation")
router.register("diagnoses", DiagnosisViewSet, basename="diagnosis")
router.register("prescriptions", PrescriptionViewSet, basename="prescription")
router.register("referrals", ReferralViewSet, basename="referral")
router.register("lab-tests", LabTestViewSet, basename="lab-test")
router.register("lab-requests", LabRequestViewSet, basename="lab-request")

urlpatterns = router.urls