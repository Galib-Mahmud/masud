from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from .models import User, Post, District, ServiceOption, OTPLog


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['phone', 'name', 'profile_thumb', 'is_active', 'created_at']
    list_filter = ['is_active', 'is_staff', 'created_at']
    search_fields = ['phone', 'name']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at']

    fieldsets = (
        (None, {'fields': ('phone', 'password')}),
        ('Personal Info', {'fields': ('name', 'profile_image')}),
        ('Location & Services', {'fields': ('districts', 'services')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('phone', 'name', 'password1', 'password2'),
        }),
    )

    def profile_thumb(self, obj):
        if obj.profile_image:
            return format_html('<img src="{}" width="40" height="40" style="border-radius:50%"/>', obj.profile_image.url)
        return '—'
    profile_thumb.short_description = 'Photo'


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ['id', 'user_phone', 'service_option', 'district', 'is_active', 'created_at']
    list_filter = ['is_active', 'district', 'created_at']
    search_fields = ['user__phone', 'user__name', 'service_option', 'district', 'description']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at']
    list_per_page = 50

    def user_phone(self, obj):
        return obj.user.phone
    user_phone.short_description = 'User'


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_default', 'created_by', 'created_at']
    list_filter = ['is_default']
    search_fields = ['name']
    ordering = ['name']


@admin.register(ServiceOption)
class ServiceOptionAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_default', 'created_by', 'created_at']
    list_filter = ['is_default']
    search_fields = ['name']
    ordering = ['name']


@admin.register(OTPLog)
class OTPLogAdmin(admin.ModelAdmin):
    list_display = ['phone', 'is_used', 'created_at', 'expires_at', 'ip_address']
    list_filter = ['is_used', 'created_at']
    search_fields = ['phone', 'ip_address']
    ordering = ['-created_at']
    readonly_fields = ['phone', 'otp_hash', 'created_at', 'expires_at', 'ip_address']
