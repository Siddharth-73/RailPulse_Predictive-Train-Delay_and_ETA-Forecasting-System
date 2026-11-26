from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.db import models


class ApplicationUserManager(BaseUserManager):
    """Create users by email and reserve the ADMIN role for trusted creation paths."""

    def create_user(self, email=None, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        extra_fields.pop("role", None)
        extra_fields.pop("is_staff", None)
        extra_fields.pop("is_superuser", None)
        extra_fields["role"] = self.model.Role.USER
        extra_fields["is_staff"] = False
        extra_fields["is_superuser"] = False
        return self._create_user(email, password, **extra_fields)

    def _create_user(self, email, password, **extra_fields):
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email=None, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        admin_email = settings.ADMIN_EMAIL
        if not admin_email:
            raise ValueError("Set ADMIN_EMAIL before creating the configured superuser.")
        normalized_email = self.normalize_email(email).lower()
        if normalized_email != admin_email:
            raise ValueError("The superuser email must match the configured ADMIN_EMAIL.")
        extra_fields["role"] = self.model.Role.ADMIN
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_active"] = True
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        USER = "USER", "User"
        ADMIN = "ADMIN", "Admin"

    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=5, choices=Role.choices, default=Role.USER)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = ApplicationUserManager()

    def __str__(self):
        return self.email


class AccountActionToken(models.Model):
    class Purpose(models.TextChoices):
        VERIFY_EMAIL = "VERIFY_EMAIL", "Verify email"
        PASSWORD_RESET = "PASSWORD_RESET", "Password reset"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="action_tokens")
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("user", "purpose", "consumed_at"), name="acct_token_user_purpose_idx"),
            models.Index(fields=("expires_at",), name="acct_token_expires_idx"),
        ]

    def __str__(self):
        return f"{self.get_purpose_display()} token for user {self.user_id}"
