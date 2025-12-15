# accounts/views.py
from rest_framework import viewsets, permissions, filters
from rest_framework.pagination import PageNumberPagination
from .models import User
from .serializers import LogoutSerializer, PlayerStaffSerializer, TokenObtainPairWithVersionSerializer, UserSerializer,EmailTokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView
from .serializers import (
    ForgotPasswordSerializer, VerifyResetCodeSerializer, ResetPasswordSerializer
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status, views
from django.conf import settings
from rest_framework.generics import GenericAPIView
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as drf_serializers
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework import generics, permissions
from notification.services import notify_new_user,notify_user_updated
from .pagination import CustomPagination
class TokenObtainPairWithVersionView(TokenObtainPairView):
    serializer_class = TokenObtainPairWithVersionSerializer

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        
        # If successful, wrap response data with a success message
        if response.status_code == status.HTTP_200_OK:
            email = request.data.get("email")
            user = User.objects.get(email=email)
            fcm_token = request.data.get("fcm_token")
            fcm_type = request.data.get("fcm_type")
            if fcm_token:
                user.fcm_token = fcm_token
            if fcm_type:
                user.fcm_type = fcm_type
            if fcm_token or fcm_type:
                user.save(update_fields=["fcm_token", "fcm_type"])
            return Response(
                {
                    "message": "You have logged in successfully.",
                    "data": response.data
                },
                status=status.HTTP_200_OK
            )
        return response

class PlayerStaffListView(generics.ListAPIView):
    serializer_class = PlayerStaffSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return User.objects.filter(role__in=[User.Role.PLAYER, User.Role.STAFF])

class IsAdminOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and getattr(u, "role", None) == "admin")

# class UserPagination(PageNumberPagination):
#     page_size = 20
#     page_size_query_param = "page_size"
#     max_page_size = 100

class UserViewSet(viewsets.ModelViewSet):
    """
    Admin-only CRUD for platform users with nested permissions.
    List shows name, role, email (matches the UI list in Figma).
    """
    queryset = User.objects.select_related("permissions").all().order_by("id")
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = CustomPagination
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["full_name", "email", "role", "team"]
    ordering_fields = ["full_name", "email", "role"]

    def _check_manage_permission(self, request, instance=None):
        """Helper: allow full CRUD if manage_users=True, else restrict."""
        user_perm = getattr(request.user, "permissions", None)
        has_manage = getattr(user_perm, "manage_users", False)

        if has_manage:
            return None  # allowed

        # ❌ Deny with consistent API response
        if self.action in ["create", "destroy", "list"]:
            return Response(
                {"message": "You do not have permission to manage users."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if self.action in ["update", "partial_update", "retrieve"]:
            if instance and instance != request.user:
                return Response(
                    {"message": "You can only edit your own profile."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        return None

    def create(self, request, *args, **kwargs):
        error = self._check_manage_permission(request)
        if error: 
            return error
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_user = serializer.save()
        notify_new_user(new_user, request.user)

        return Response(
            {
                "message": "User created successfully.",
                "data": UserSerializer(new_user, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        error = self._check_manage_permission(request, instance)
        if error: 
            return error
        # Get only User model fields for comparison (exclude permission fields)
        user_fields = [f.name for f in instance._meta.fields]
        old_data = {}
        
        for field_name in request.data.keys():
            # Skip permission fields that use bracket notation
            if field_name.startswith("permissions[") and field_name.endswith("]"):
                continue
            # Only get old data for actual User model fields
            if field_name in user_fields:
                old_data[field_name] = getattr(instance, field_name, None)

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated_user = serializer.save()

        # Detect changes only for User model fields
        changed_fields = []
        for field_name, old_val in old_data.items():
            new_val = getattr(updated_user, field_name, None)
            if new_val != old_val:
                changed_fields.append(field_name)
        
        if changed_fields:
            notify_user_updated(updated_user, request.user, field_names=changed_fields)

        return Response(
            {
                "message": "User updated successfully.",
                "data": UserSerializer(updated_user, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )


    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.is_superuser:
            return Response(
                {"message": "Superuser accounts cannot be deleted via API. Please use the Django Admin panel."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        error = self._check_manage_permission(request, instance)
        if error: 
            return error
        user_id = instance.id
        instance.delete()
        return Response(
            {"message": "User deleted successfully"},
            status=status.HTTP_204_NO_CONTENT,
        )
    def list(self, request, *args, **kwargs):
        error = self._check_manage_permission(request)
        if error: return error
        response = super().list(request, *args, **kwargs)
        return Response(
            {
                "message": "Users fetched successfully.",
                "data": response.data,
            },
            status=status.HTTP_200_OK,
        )

    # ✅ Override retrieve
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        error = self._check_manage_permission(request)
        if error: return error
        serializer = self.get_serializer(instance)
        return Response(
            {
                "message": "User details fetched successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )




class LoginView(TokenObtainPairView):
    """
    POST email & password -> access/refresh + user & permissions
    """
    permission_classes = [AllowAny]
    serializer_class = EmailTokenObtainPairSerializer


class ForgotPasswordView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = ForgotPasswordSerializer

    def post(self, request):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response({"message": "If the email exists, a code has been sent."})

class VerifyResetCodeView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = VerifyResetCodeSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["settings"] = settings           # used for MAX_ATTEMPTS, TTL, etc.
        return ctx

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.save()             # -> {"reset_token": "...", "expires_at": "..."}
        return Response({"message": "The reset code has been verified successfully.","data":data}, status=status.HTTP_200_OK)


class ResetPasswordView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class=ResetPasswordSerializer

    def post(self, request):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response({"message": "Your password has been changed successfully."}, status=status.HTTP_200_OK)
    

# @extend_schema(
#     tags=["Auth"], security=[],   # public; no Bearer lock in Swagger
#     request=LogoutSerializer,
#     responses={200: inline_serializer(name="LogoutResponse", fields={"message": drf_serializers.CharField()})},
#     description="Blacklist the provided refresh token."
# )
class LogoutView(GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):
        # Blacklist the provided refresh token (if you send it from client)
        refresh = request.data.get('refresh')
        if refresh:
            try:
                token = RefreshToken(refresh)
                token.blacklist()
            except Exception:
                pass
        # Bump token_version to kill access tokens immediately
        u = request.user
        u.token_version = u.token_version + 1
        u.fcm_token = None
        u.fcm_type = None
        u.save(update_fields=["token_version", "fcm_token", "fcm_type"])
        return Response({"message": "You have been logged out successfully."}, status=status.HTTP_200_OK)