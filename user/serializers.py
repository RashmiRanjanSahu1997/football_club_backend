# accounts/serializers.py
from django.conf import settings
from django.db import transaction
from django.utils.crypto import get_random_string
from django.core.mail import send_mail
from rest_framework import serializers
from .models import User, UserPermissions
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework.exceptions import AuthenticationFailed
from django.contrib.auth import get_user_model
import random
from django.utils import timezone
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import PasswordResetRequest
import uuid
from django.contrib.auth.password_validation import validate_password
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from django.db import transaction
from django.db import models
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.timezone import now
import os
from email.mime.image import MIMEImage

User = get_user_model()

import json


class TokenObtainPairWithVersionSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['tv'] = user.token_version
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        # self.user is the authenticated user here
        self.user.token_version = models.F('token_version') + 1
        self.user.save(update_fields=['token_version'])
        self.user.refresh_from_db()  # load incremented value

        # rebuild tokens so they include the new tv
        refresh = self.get_token(self.user)
        data['refresh'] = str(refresh)
        data['access'] = str(refresh.access_token)
        u = self.user
        payload_user = {
            "id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "team": u.team,
            "mobile_number":u.mobile_number,
            "gender":u.gender,
            "date_of_birth":u.date_of_birth,
            "profile_photo": u.profile_photo.url if u.profile_photo and hasattr(u.profile_photo, "url") else None


        }
        perm = getattr(u, "permissions", None)
        payload_perms = UserPermissionsSerializer(perm).data if perm else {}

        data.update({"user": payload_user, "permissions": payload_perms})
        # return data
        return data

class UserPermissionsSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPermissions
        exclude = ("id", "user")

    def validate(self, data):
        # Gate: if any sub-permission true, ensure corresponding view flag true
        def require_view(view_key, keys):
            if any(data.get(k, getattr(self.instance, k, False)) for k in keys):
                if not data.get(view_key, getattr(self.instance, view_key, False)):
                    raise serializers.ValidationError(
                        {view_key: "Must be true if any subordinate permissions are enabled."}
                    )

        require_view("training_view", ["training_create", "training_edit", "training_delete"])
        require_view("apparel_view", [
            "apparel_store", "apparel_delivered", "apparel_requested",
            "apparel_create_add_apparel", "apparel_create_delivery",
            "apparel_edit", "apparel_delete",
        ])
        require_view("facility_view", [
            "facility_list", "facility_bookings",
            "facility_create_add_facility", "facility_create_reserve",
            "facility_edit", "facility_delete",
        ])
        return data


class UserSerializer(serializers.ModelSerializer):
    permissions = UserPermissionsSerializer(required=False)
    photo_name =serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = [
            "id", "email", "role", "full_name", "mobile_number",
            "profile_photo", "date_of_birth", "gender", "team",
            "permissions","photo_name"
        ]
        read_only_fields = ["id"]

    def to_internal_value(self, data):
        # Convert QueryDict to regular dict if needed
        if hasattr(data, 'copy'):
            data = data.copy()
        else:
            data = data.copy()
        
        # Debug logging
        print(f"Original data keys: {list(data.keys())}")
        print(f"Original data: {data}")

        # Case 1: JSON string for permissions
        if "permissions" in data and isinstance(data["permissions"], str):
            try:
                data["permissions"] = json.loads(data["permissions"])
                print(f"Parsed JSON permissions: {data['permissions']}")
            except json.JSONDecodeError:
                raise serializers.ValidationError(
                    {"permissions": "Invalid format. Must be valid JSON."}
                )

        # Case 2: permissions[...] style (form-data with bracket keys)
        perms = {}
        for key in list(data.keys()):
            if key.startswith("permissions[") and key.endswith("]"):
                inner = key[len("permissions["):-1]
                val = data.get(key)
                
                # Handle QueryDict values (which are lists)
                if isinstance(val, list) and len(val) == 1:
                    val = val[0]
                
                # Convert string values to appropriate types
                if isinstance(val, str):
                    if val.lower() in ["true", "1", "yes", "on"]:
                        perms[inner] = True
                    elif val.lower() in ["false", "0", "no", "off"]:
                        perms[inner] = False
                    else:
                        # Keep as string if it's not a boolean-like value
                        perms[inner] = val
                else:
                    perms[inner] = val
                    
                data.pop(key)
        
        # Convert data to regular dict to avoid QueryDict issues
        if hasattr(data, 'dict'):
            regular_data = data.dict()
        else:
            regular_data = dict(data)
                
        if perms:
            regular_data["permissions"] = perms
            print(f"Processed form-data permissions: {perms}")

        print(f"Final data before validation: {regular_data}")
        return super().to_internal_value(regular_data)




    def get_photo_name(self, obj):   # 👈 new method
        if obj.profile_photo:
            return obj.profile_photo.name.split("/")[-1]   # e.g. "Image.jpg"
        return None

    def validate(self, attrs):
        role = attrs.get("role", getattr(self.instance, "role", None))
        if role == User.Role.PLAYER:
            for f in ("date_of_birth", "gender", "team"):
                val = attrs.get(f) if f in attrs else getattr(self.instance, f, None) if self.instance else None
                if not val:
                    raise serializers.ValidationError({f: "Required for Player."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        print(f"Creating user with validated_data: {validated_data}")
        permissions_data = validated_data.pop("permissions", None)
        print(f"Permissions data to create: {permissions_data}")

        raw_password = get_random_string(length=10)
        user = User(**validated_data)
        user.set_password(raw_password)
        user.save()
        
        if permissions_data:
            try:
                user_permissions = UserPermissions.objects.create(user=user, **permissions_data)
                print(f"Successfully created permissions: {user_permissions}")
            except Exception as e:
                print(f"Error creating permissions: {e}")
                raise serializers.ValidationError(f"Error creating permissions: {str(e)}")
        else:
            user_permissions = UserPermissions.objects.create(user=user)
            print(f"Created default permissions: {user_permissions}")

        context = {
            "user_name": user.full_name or user.email,
            "role": user.get_role_display() if hasattr(user, "get_role_display") else user.role,
            "admin_name": self.context["request"].user.full_name if self.context.get("request") else "Admin",
            "user_email": user.email,
            "temp_password": raw_password,
            "login_url": os.getenv("FRONTEND_LOGIN_URL", "https://your-frontend.com/login"),
            "year": now().year,
        }

        subject = "Your GXD F.C. Account Has Been Created"
        from_email = None
        to = [user.email]

        html_content = render_to_string("User_Creation.html", context)
        text_content = f"""
        Hello {context['user_name']},

        Your account has been created at GXD F.C.
        Login Email: {context['user_email']}
        Temporary Password: {context['temp_password']}
        Please change your password after first login.
        """

        msg = EmailMultiAlternatives(subject, text_content, from_email, to)
        msg.attach_alternative(html_content, "text/html")

        # 🔹 Attach logo inline
        logo_path = os.path.join(settings.BASE_DIR, "static", "images", "logo.png")  # adjust path
        try:
            with open(logo_path, "rb") as f:
                logo = MIMEImage(f.read())
                logo.add_header("Content-ID", "<logo>")  # must match cid:logo in HTML
                logo.add_header("Content-Disposition", "inline", filename="logo.png")
                msg.attach(logo)
        except FileNotFoundError:
            print("⚠️ Logo file not found at:", logo_path)

        msg.send()

        return user

    @transaction.atomic
    def update(self, instance, validated_data):
        print(f"Updating user with validated_data: {validated_data}")
        permissions_data = validated_data.pop("permissions", None)
        print(f"Permissions data to update: {permissions_data}")

        # Update user fields (excluding permissions which we handle separately)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()

        # Handle permissions separately
        if permissions_data is not None:
            try:
                perm = getattr(instance, "permissions", None)
                if perm is None:
                    perm = UserPermissions.objects.create(user=instance)
                    print("Created new permissions object")
                
                serializer = UserPermissionsSerializer(instance=perm, data=permissions_data, partial=True)
                serializer.is_valid(raise_exception=True)
                updated_perm = serializer.save()
                print(f"Successfully updated permissions: {updated_perm}")
            except Exception as e:
                print(f"Error updating permissions: {e}")
                raise serializers.ValidationError(f"Error updating permissions: {str(e)}")

        return instance

class PlayerStaffSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "mobile_number", "profile_photo", "team", "date_of_birth", "gender"]



class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Login with email & password. Adds role/email/name to JWT claims.
    Also returns user + permissions in the response body.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["email"] = user.email
        token["name"] = user.full_name
        return token

    def validate(self, attrs):
        # TokenObtainPairSerializer already uses USERNAME_FIELD (= email)
        data = super().validate(attrs)

        user = self.user
        if not user.is_active:
            raise AuthenticationFailed("Account is disabled.", code="user_inactive")

        # Minimal user profile in response body (not in token)
        payload_user = {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "team": user.team,
        }

        perm = getattr(user, "permissions", None)
        payload_perms = UserPermissionsSerializer(perm).data if perm else {}

        data.update({
            "user": payload_user,
            "permissions": payload_perms,
        })
        return data



def generate_code():
    return f"{random.randint(0, 999999):06d}"  # six digits
class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        if not user:
            # Return an explicit error if the email doesn't exist
            # (If you prefer 404 instead of 400, see note below)
            raise serializers.ValidationError({"email": "No account found with this email."})

        # simple cooldown (optional)
        last = PasswordResetRequest.objects.filter(user=user, is_used=False).order_by("-created_at").first()
        if last and (timezone.now() - last.created_at).total_seconds() < 60:
            raise serializers.ValidationError("Please wait a minute before requesting another code.")

        attrs["user"] = user
        return attrs

    def create(self, validated_data):
        user = validated_data["user"]

        # Invalidate older requests
        PasswordResetRequest.objects.filter(user=user, is_used=False).delete()

        pr = PasswordResetRequest(user=user)
        code = generate_code()
        pr.set_code(code)
        pr.save()

        context = {
            "user_name": user.full_name or user.email,
            "verification_code": code,
            "support_email": "support@yourdomain.com",
            "year": timezone.now().year,
        }
        html_content = render_to_string("Forgot_Password.html", context)

        # ✅ Create email
        subject = "Your Password Reset Code"
        from_email = None
        to = [user.email]

        msg = EmailMultiAlternatives(subject, "", from_email, to)
        msg.attach_alternative(html_content, "text/html")

        # ✅ Embed logo
        logo_path = os.path.join(settings.BASE_DIR, "static", "images", "logo.png") 
        if os.path.exists(logo_path):
            from django.core.mail import EmailMessage
            from email.mime.image import MIMEImage
            with open(logo_path, "rb") as f:
                logo = MIMEImage(f.read())
                logo.add_header("Content-ID", "<logo>")
                msg.attach(logo)

        msg.send()

        return {"sent": True}


class VerifyResetCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(min_length=6, max_length=6)

    def validate(self, attrs):
        email = attrs["email"].lower().strip()
        code = attrs["code"].strip()
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid code or email.")

        pr = PasswordResetRequest.objects.filter(user=user, is_used=False).order_by("-created_at").first()
        if not pr or pr.is_expired():
            raise serializers.ValidationError("Code expired. Please request a new one.")

        max_attempts = getattr(self.context.get("settings"), "PASSWORD_RESET_MAX_ATTEMPTS", 5)
        if pr.attempts >= max_attempts:
            raise serializers.ValidationError("Too many attempts. Please request a new code.")

        if not pr.check_code(code):
            pr.attempts += 1
            pr.save(update_fields=["attempts", "updated_at"])
            raise serializers.ValidationError("Invalid code. Please try again.")

        attrs["user"] = user
        attrs["pr"] = pr
        return attrs

    def create(self, validated):
        pr: PasswordResetRequest = validated["pr"]
        pr.verified_at = timezone.now()
        pr.reset_token = uuid.uuid4()
        pr.save(update_fields=["verified_at", "reset_token", "updated_at"])
        return {"reset_token": str(pr.reset_token), "expires_at": pr.expires_at}

class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    reset_token = serializers.UUIDField()
    new_password = serializers.CharField(min_length=8, write_only=True)
    confirm_password = serializers.CharField(min_length=8, write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})

        email = attrs["email"].lower().strip()
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid reset token or email.")

        try:
            pr = PasswordResetRequest.objects.get(
                user=user,
                reset_token=attrs["reset_token"],
                is_used=False
            )
        except PasswordResetRequest.DoesNotExist:
            raise serializers.ValidationError("Invalid reset token or email.")

        if pr.is_expired():
            raise serializers.ValidationError("Reset token expired. Please request a new code.")
        if not pr.verified_at:
            raise serializers.ValidationError("Code not verified yet.")

        # Run validators WITH user context (important for similarity checks)
        validate_password(attrs["new_password"], user=user)

        attrs["user"] = user
        attrs["pr"] = pr
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = validated_data["user"]
        pr = validated_data["pr"]

        user.set_password(validated_data["new_password"])
        user.save(update_fields=["password"])

        pr.is_used = True
        pr.save(update_fields=["is_used", "updated_at"])

        # Optional confirmation email
        send_mail(
            subject="Your password was changed",
            message="Your password has been successfully updated.",
            from_email=None,
            recipient_list=[user.email],
            fail_silently=True,
        )

        return {"reset": True}
    

class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate(self, attrs):
        token = attrs.get("refresh")
        if not token:
            raise serializers.ValidationError({"refresh": "This field is required."})
        self.token = token
        return attrs

    def save(self, **kwargs):
        try:
            RefreshToken(self.token).blacklist()
        except TokenError:
            # Choose either to expose error or be idempotent.
            # Raise for explicit error:
            raise serializers.ValidationError({"refresh": "Invalid or expired token."})