# INTERVIEW TALKING POINT: /me/ endpoint scoped strictly to request.user —
# no pk in URL means no IDOR surface at all.

from rest_framework import generics, permissions
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema
from .models import CustomUser
from .serializers import UserSerializer, UserUpdateSerializer, RegisterSerializer


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        summary="Register a new user",
        responses={201: UserSerializer},
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class MeView(generics.RetrieveUpdateAPIView):
    """
    GET  /api/v1/users/me/  → current user profile
    PATCH /api/v1/users/me/ → update only first_name / last_name
    """
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return UserUpdateSerializer
        return UserSerializer

    def get_object(self):
        # Always scoped to the authenticated user — no pk lookup, no IDOR.
        return self.request.user

    @extend_schema(summary="Get current user profile", responses={200: UserSerializer})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Update current user profile", responses={200: UserSerializer})
    def patch(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)
