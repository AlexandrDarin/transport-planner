from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from trips_app.models import Trip
from .models import User


class CreatedTripInline(admin.TabularInline):
    model = Trip
    fk_name = "owner"
    extra = 0
    fields = ("route", "passenger", "trip_date", "status")
    readonly_fields = fields
    can_delete = False
    show_change_link = True


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "name", "email", "is_staff", "is_active")
    search_fields = ("username", "name", "email")
    ordering = ("username",)
    inlines = (CreatedTripInline,)

    fieldsets = UserAdmin.fieldsets + (
        ("Данные профиля", {"fields": ("name",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Данные профиля", {"fields": ("name", "email")}),
    )
