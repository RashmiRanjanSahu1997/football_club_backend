from django.contrib import admin

# Register your models here.
# accounts/admin.py
from django.contrib import admin
from .models import User, UserPermissions

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id", "email", "role", "full_name", "team")
    search_fields = ("email", "full_name", "team")
    list_filter = ("role",)

@admin.register(UserPermissions)
class UserPermissionsAdmin(admin.ModelAdmin):
    list_display = ("user", "manage_users", "training_view", "apparel_view", "facility_view")
    search_fields = ("user__email",)
