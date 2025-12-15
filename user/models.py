# accounts/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import RegexValidator
import uuid
from django.contrib.auth.base_user import BaseUserManager
from django.conf import settings
from django.utils import timezone
from django.contrib.auth.hashers import make_password, check_password
from datetime import timedelta

class TimeStampedUUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)  # = create_date
    updated_at = models.DateTimeField(auto_now=True)                     # = write_date / update_at

    class Meta:
        abstract = True
        ordering = ["-created_at"]
        get_latest_by = "created_at"

class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The Email must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        # Optional: set your role for superusers
        extra_fields.setdefault("role", "admin")

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)
class User(TimeStampedUUIDModel,AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        COACH = "coach", "Coach"
        LOGISTICS = "logistics", "Logistics"
        STAFF = "staff", "Staff"
        PLAYER = "player", "Player"

    username = None        
    first_name = None  # remove inherited field
    last_name = None   # remove inherited field   
    full_name = models.CharField(max_length=255, blank=True)           # <-- important
    email = models.EmailField(unique=True)

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STAFF)
    mobile_number = models.CharField(
        max_length=20, blank=True,
        validators=[RegexValidator(r"^[0-9+\-\s]+$")]
    )
    profile_photo = models.ImageField(upload_to='users/',null=True, blank=True)
    token_version = models.PositiveIntegerField(default=0)
    # Player-only fields
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, blank=True)  # e.g., "Male/Female/Other"
    team = models.CharField(max_length=120, blank=True)
    fcm_token = models.TextField(null=True, blank=True)
    fcm_type= models.TextField(null=True, blank=True)
    # Use email as the login identifier
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []  # no username required
    objects = UserManager()  

    def clean(self):
        # Enforce Player-only requireds
        from django.core.exceptions import ValidationError
        if self.role == self.Role.PLAYER:
            if not self.date_of_birth or not self.gender or not self.team:
                raise ValidationError("Player must have date_of_birth, gender, and team.")
        else:
            # Non-players: clear optional player fields if present
            if self.date_of_birth is not None or self.gender or self.team:
                # Non-fatal: we just allow blank/None; serializers will manage input
                ...

    def __str__(self):
        return self.full_name or self.email

class UserPermissions(TimeStampedUUIDModel):
    """
    Granular module permissions. 'view' gates the others (create/edit/delete).
    """
    user = models.OneToOneField(User, related_name="permissions", on_delete=models.CASCADE)

    # Manage Users (simple gate)
    manage_users = models.BooleanField(default=False)

    # Training Management
    training_view = models.BooleanField(default=False)
    training_create = models.BooleanField(default=False)
    training_edit = models.BooleanField(default=False)
    training_delete = models.BooleanField(default=False)

    # Apparel Management
    apparel_view = models.BooleanField(default=False)
    apparel_store = models.BooleanField(default=False)       # Inventory/Store access
    apparel_delivered = models.BooleanField(default=False)   # Mark delivered
    apparel_requested = models.BooleanField(default=False)   # View/handle requests

    apparel_create_add_apparel = models.BooleanField(default=False)
    apparel_create_delivery = models.BooleanField(default=False)
    apparel_edit = models.BooleanField(default=False)
    apparel_delete = models.BooleanField(default=False)

    # Facility Management
    facility_view = models.BooleanField(default=False)
    facility_list = models.BooleanField(default=False)
    facility_bookings = models.BooleanField(default=False)

    facility_create_add_facility = models.BooleanField(default=False)
    facility_create_reserve = models.BooleanField(default=False)
    facility_edit = models.BooleanField(default=False)
    facility_delete = models.BooleanField(default=False)

    def enforce_view_gates(self):
        """
        Disable subordinate flags if parent 'view' is false.
        """
        # Training
        if not self.training_view:
            self.training_create = self.training_edit = self.training_delete = False

        # Apparel
        if not self.apparel_view:
            self.apparel_store = self.apparel_delivered = self.apparel_requested = False
            self.apparel_create_add_apparel = self.apparel_create_delivery = False
            self.apparel_edit = self.apparel_delete = False

        # Facility
        if not self.facility_view:
            self.facility_list = self.facility_bookings = False
            self.facility_create_add_facility = self.facility_create_reserve = False
            self.facility_edit = self.facility_delete = False

    def save(self, *args, **kwargs):
        self.enforce_view_gates()
        super().save(*args, **kwargs)


def _default_expiry():
    ttl = getattr(settings, "PASSWORD_RESET_CODE_TTL_MINUTES", 10)
    return timezone.now() + timedelta(minutes=ttl)

class PasswordResetRequest(TimeStampedUUIDModel):
    """
    One record per reset attempt. Stores hashed 6-digit code and an optional reset_token
    issued after successful code verification.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_resets")
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField(default=_default_expiry, db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    is_used = models.BooleanField(default=False)          # consumed by reset-password
    verified_at = models.DateTimeField(null=True, blank=True)
    reset_token = models.UUIDField(null=True, blank=True, unique=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "is_used", "expires_at"]),
        ]

    # Helpers
    def set_code(self, code: str):
        self.code_hash = make_password(code)

    def check_code(self, code: str) -> bool:
        return check_password(code, self.code_hash)

    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at