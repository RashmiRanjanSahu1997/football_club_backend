from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import TrainingSessionViewSet, AttendanceViewSet,CoachListView

router = DefaultRouter()
router.register(r"sessions", TrainingSessionViewSet, basename="training_session")
router.register(r"attendance", AttendanceViewSet, basename="attendance")

urlpatterns = [
    path("", include(router.urls)),
    path("coach/", CoachListView.as_view(), name="coach-list"),

]