# INTERVIEW TALKING POINT: The refresh token lives in an HttpOnly + Secure +
# SameSite cookie — JS cannot read it, so XSS cannot steal it. The access
# token is returned only in the JSON body and stored in-memory by Angular.

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from apps.users.serializers import UserSerializer


class CookieTokenObtainPairView(TokenObtainPairView):
    """
    POST /api/v1/token/login/
    Returns access token in JSON body, plants refresh token in HttpOnly cookie.
    """

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0])

        tokens = serializer.validated_data
        access = tokens["access"]
        refresh = tokens["refresh"]

        user = serializer.user
        response = Response(
            {
                "access": access,
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )

        # Plant refresh token in HttpOnly cookie — JS cannot read this
        is_secure = not getattr(settings, "DEBUG", True)
        response.set_cookie(
            key="refresh_token",
            value=refresh,
            httponly=True,
            secure=is_secure,
            samesite="Lax" if settings.DEBUG else "None",
            max_age=7 * 24 * 60 * 60,  # 7 days
            path="/api/v1/token/refresh/",  # restrict cookie scope
        )

        return response


class CookieTokenRefreshView(TokenRefreshView):
    """
    POST /api/v1/token/refresh/
    Reads refresh token from HttpOnly cookie, rotates it, returns new access token.
    On second 401 (refresh token also expired) the Angular interceptor redirects to /login.
    """

    def post(self, request, *args, **kwargs):
        # Extract refresh token from HttpOnly cookie (not request body)
        refresh_token = request.COOKIES.get("refresh_token")

        if not refresh_token:
            return Response(
                {"detail": "Refresh token not found."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = self.get_serializer(data={"refresh": refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError:
            return Response(
                {"detail": "Token is invalid or expired."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        tokens = serializer.validated_data
        response = Response({"access": tokens["access"]}, status=status.HTTP_200_OK)

        # Rotate the refresh cookie
        is_secure = not getattr(settings, "DEBUG", True)
        response.set_cookie(
            key="refresh_token",
            value=tokens["refresh"],
            httponly=True,
            secure=is_secure,
            samesite="Lax" if settings.DEBUG else "None",
            max_age=7 * 24 * 60 * 60,
            path="/api/v1/token/refresh/",
        )

        return response
