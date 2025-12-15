from rest_framework.routers import DefaultRouter
from .views import FacilityViewSet, FacilityBookingViewSet

router = DefaultRouter()
router.register(r'facilities', FacilityViewSet, basename='facility')
router.register(r'facility-bookings', FacilityBookingViewSet, basename='facility-booking')

urlpatterns = router.urls
