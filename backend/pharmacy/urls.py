from rest_framework.routers import DefaultRouter

from .views import DispensingViewSet, DrugViewSet, StockBatchViewSet, StockMovementViewSet

router = DefaultRouter()
router.register("pharmacy/drugs", DrugViewSet, basename="drug")
router.register("pharmacy/batches", StockBatchViewSet, basename="stock-batch")
router.register("pharmacy/movements", StockMovementViewSet, basename="stock-movement")
router.register("pharmacy/dispensings", DispensingViewSet, basename="dispensing")

urlpatterns = router.urls