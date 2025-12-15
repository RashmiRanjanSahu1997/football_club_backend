# accounts/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ForgotPasswordView, LoginView, LogoutView, PlayerStaffListView, ResetPasswordView, TokenObtainPairWithVersionView, UserViewSet, VerifyResetCodeView

router = DefaultRouter()
router.register(r"users", UserViewSet, basename="user")

urlpatterns = [
    path("", include(router.urls)),
    path("user/login/", TokenObtainPairWithVersionView.as_view(), name="token_obtain_pair"),
    path("user/forgot-password/", ForgotPasswordView.as_view(), name="forgot_password"),
    path("user/verify-reset-code/", VerifyResetCodeView.as_view(), name="verify_reset_code"),
    path("user/reset-password/", ResetPasswordView.as_view(), name="reset_password"),
    path("user/logout/", LogoutView.as_view(), name="auth_logout"),
    path("player-staff/", PlayerStaffListView.as_view(), name="player-staff-list"),
]
