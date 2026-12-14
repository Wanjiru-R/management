from rest_framework.routers import DefaultRouter

from .views import InvoiceViewSet, PaymentViewSet, ServiceViewSet

router = DefaultRouter()
router.register("billing/services", ServiceViewSet, basename="service")
router.register("billing/invoices", InvoiceViewSet, basename="invoice")
router.register("billing/payments", PaymentViewSet, basename="payment")

urlpatterns = router.urls