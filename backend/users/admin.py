from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # Never display encrypted fields in admin.
    readonly_fields = ("created_at", "updated_at", "alpaca_key_is_set", "claude_key_is_set")
    fieldsets = UserAdmin.fieldsets + (  # type: ignore[operator]
        ("API Keys", {"fields": ("alpaca_key_is_set", "claude_key_is_set")}),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )
