# INTERVIEW TALKING POINT: The refresh token is planted in an HttpOnly cookie
# by the server — JS can never read it, preventing XSS token theft.

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from apps.users.token_views import CookieTokenObtainPairView, CookieTokenRefreshView

urlpatterns = [
    path("login/", CookieTokenObtainPairView.as_view(), name="token-obtain"),
    path("refresh/", CookieTokenRefreshView.as_view(), name="token-refresh"),
]
