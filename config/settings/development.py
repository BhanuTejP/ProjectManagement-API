# INTERVIEW TALKING POINT: Dev settings never touch production — DEBUG=True
# enables the browsable API and detailed error pages locally.

from .base import *

DEBUG = True
ALLOWED_HOSTS = ["*"]

# CORS: allow Angular dev server
CORS_ALLOWED_ORIGINS = [
    "http://localhost:4200",
]
CORS_ALLOW_CREDENTIALS = True  # required for HttpOnly cookie to be sent cross-origin

# Refresh token cookie settings for local dev (http, not https)
SIMPLE_JWT_COOKIE_SECURE = False
SIMPLE_JWT_COOKIE_SAMESITE = "Lax"

# Use console email backend in dev
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
