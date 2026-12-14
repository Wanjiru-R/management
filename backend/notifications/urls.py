from rest_framework.routers import DefaultRouter

from .views import ScheduledSMSViewSet, SMSLogViewSet, SMSTemplateViewSet

router = DefaultRouter()
router.register("sms/templates", SMSTemplateViewSet, basename="sms-template")
router.register("sms/logs", SMSLogViewSet, basename="sms-log")
router.register("sms/scheduled", ScheduledSMSViewSet, basename="sms-scheduled")

urlpatterns = router.urls