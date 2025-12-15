# apparel/urls.py
from rest_framework.routers import DefaultRouter
from .views import ApparelViewSet, ApparelRequestViewSet

router = DefaultRouter()
router.register(r"apparels", ApparelViewSet, basename="apparels")
router.register(r"requests", ApparelRequestViewSet, basename="apparels-requests")

urlpatterns = router.urls
