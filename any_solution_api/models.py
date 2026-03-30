from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
import uuid


class UserManager(BaseUserManager):
    def create_user(self, phone, **extra_fields):
        if not phone:
            raise ValueError('Phone number is required')
        user = self.model(phone=phone, **extra_fields)
        user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        user = self.model(phone=phone, **extra_fields)
        if password:
            user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser, PermissionsMixin):
    phone = models.CharField(max_length=20, unique=True, db_index=True)
    name = models.CharField(max_length=100, blank=True, default='')
    profile_image = models.ImageField(
        upload_to='profiles/', null=True, blank=True
    )
    districts = models.JSONField(default=list, blank=True)
    services = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return f"{self.name or 'User'} ({self.phone})"

    @property
    def display_name(self):
        return self.name if self.name else self.phone

    @property
    def profile_image_url(self):
        if self.profile_image:
            return self.profile_image.url
        return None


class District(models.Model):
    """Pre-loaded districts + user-added custom ones"""
    name = models.CharField(max_length=200, unique=True)
    is_default = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_districts'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'districts'
        ordering = ['name']

    def __str__(self):
        return self.name


class ServiceOption(models.Model):
    """Pre-loaded services + user-added custom ones"""
    name = models.CharField(max_length=200, unique=True)
    is_default = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_services'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'service_options'
        ordering = ['name']

    def __str__(self):
        return self.name


class Post(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='posts'
    )
    service_option = models.CharField(max_length=200, db_index=True)
    description = models.TextField()
    district = models.CharField(max_length=200, db_index=True)
    image = models.ImageField(upload_to='posts/', null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'posts'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['district', 'service_option']),
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f"{self.user.display_name} - {self.service_option} ({self.district})"

    @property
    def short_description(self):
        if len(self.description) <= 100:
            return self.description
        return self.description[:100] + '...'


class OTPLog(models.Model):
    """Log of OTP requests for rate limiting and auditing"""
    phone = models.CharField(max_length=20, db_index=True)
    otp_hash = models.CharField(max_length=64)  # Store hashed OTP only
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        db_table = 'otp_logs'
        ordering = ['-created_at']

    def __str__(self):
        return f"OTP for {self.phone} at {self.created_at}"
