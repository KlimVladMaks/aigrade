from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # username теперь ИСУ
    list_display = ("username", "last_name", "first_name", "middle_name", "role", "is_staff", "is_superuser")
    list_filter = ("role", "is_staff", "is_superuser")
    search_fields = ("username", "last_name", "first_name", "middle_name")
    fieldsets = UserAdmin.fieldsets + (
        ("Extra fields", {"fields": ("middle_name", "role")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Extra fields", {"fields": ("middle_name", "role")}),
    )
