from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .models import AccountActionToken, User
from .serializers import (
    EmailSerializer,
    EmailTokenSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    RegistrationSerializer,
    user_payload,
)
from .services import (
    InvalidAccountToken,
    consume_account_token,
    create_account_token_raw,
    issue_account_token,
)


class RegistrationThrottle(AnonRateThrottle):
    scope = "registration"


class LoginThrottle(AnonRateThrottle):
    scope = "login"


class VerificationThrottle(AnonRateThrottle):
    scope = "verification"


class PasswordResetThrottle(AnonRateThrottle):
    scope = "password_reset"


class CsrfCookieView(APIView):
    """Issue a CSRF cookie for the SPA."""

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class MeView(APIView):
    """Return the authenticated user profile or anonymous status."""

    def get(self, request):
        if request.user.is_authenticated:
            return Response({"authenticated": True, "user": user_payload(request.user)})
        return Response({"authenticated": False, "user": None})


class RegisterView(APIView):
    throttle_classes = (RegistrationThrottle,)

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        existing = User.objects.filter(email=email).first()
        if existing:
            if existing.is_active:
                return Response(
                    {"detail": "An account with this email already exists."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            # Unverified addresses must not control credentials for this account.
            existing.set_unusable_password()
            existing.save(update_fields=("password",))
            delivery = issue_account_token(existing, AccountActionToken.Purpose.VERIFY_EMAIL)
        else:
            user = User.objects.create_user(email=email, password=None, is_active=False)
            delivery = issue_account_token(user, AccountActionToken.Purpose.VERIFY_EMAIL)

        payload = {"detail": "Registration received. Check your email for a verification link."}
        if delivery and not delivery["delivered"] and delivery.get("dev_link"):
            payload["detail"] = (
                "Account created. Email delivery via Resend test domain failed for this recipient; "
                "use the local verification link below (also printed in the Django console)."
            )
            payload["dev_link"] = delivery["dev_link"]
        return Response(payload, status=status.HTTP_201_CREATED)


class VerifyEmailView(APIView):
    throttle_classes = (VerificationThrottle,)

    def post(self, request):
        serializer = EmailTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = consume_account_token(
                serializer.validated_data["token"],
                AccountActionToken.Purpose.VERIFY_EMAIL,
            )
        except InvalidAccountToken:
            return Response(
                {"detail": "This verification link is invalid or has expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not user.is_active:
            user.is_active = True
        # The password submitted before mailbox ownership was proven is never
        # trusted. The owner sets a password immediately via a one-time setup token.
        user.set_unusable_password()
        user.save(update_fields=("is_active", "password"))
        setup_token, _ = create_account_token_raw(user, AccountActionToken.Purpose.PASSWORD_RESET)
        return Response(
            {
                "detail": "Email verified. Choose your password to finish setting up your account.",
                "password_setup_token": setup_token,
            }
        )


class ResendVerificationView(APIView):
    throttle_classes = (VerificationThrottle,)

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"], is_active=False).first()
        if user:
            issue_account_token(user, AccountActionToken.Purpose.VERIFY_EMAIL)
        return Response(
            {"detail": "If an unverified account exists for that email, a new verification link has been sent."}
        )


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    throttle_classes = (LoginThrottle,)

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        candidate = User.objects.filter(email=email).first()
        if candidate and not candidate.is_active and candidate.check_password(password):
            return Response(
                {"detail": "Please verify your email address before logging in.", "code": "email_unverified"},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = authenticate(request, username=email, password=password)
        if user is None:
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        login(request, user)
        return Response({"authenticated": True, "user": user_payload(user)})


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"authenticated": False, "user": None})


class PasswordResetRequestView(APIView):
    throttle_classes = (PasswordResetThrottle,)

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"], is_active=True).first()
        delivery = None
        if user:
            delivery = issue_account_token(user, AccountActionToken.Purpose.PASSWORD_RESET)
        payload = {"detail": "If an active account exists for that email, a password reset link has been sent."}
        if delivery and not delivery["delivered"] and delivery.get("dev_link"):
            payload["detail"] = (
                "Email delivery via Resend test domain failed for this recipient; "
                "use the local password reset link below (also printed in the Django console)."
            )
            payload["dev_link"] = delivery["dev_link"]
        return Response(payload)


class PasswordResetConfirmView(APIView):
    throttle_classes = (PasswordResetThrottle,)

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = consume_account_token(
                serializer.validated_data["token"],
                AccountActionToken.Purpose.PASSWORD_RESET,
            )
        except InvalidAccountToken:
            return Response(
                {"detail": "This password reset link is invalid or has expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(serializer.validated_data["password"])
        user.save(update_fields=("password",))
        return Response({"detail": "Password updated. You can now log in."})
