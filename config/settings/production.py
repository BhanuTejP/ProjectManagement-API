# INTERVIEW TALKING POINT: Production hardens every surface. HSTS preload,
# secure cookies, SSL redirect, and tight CORS are all required.

from .base import *
import os

DEBUG = False
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "").split(",")

# ── HTTPS enforcement ─────────────────────────────────────────────────────────
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 63072000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# ── Secure cookies ────────────────────────────────────────────────────────────
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"

# ── CORS: production domains only ─────────────────────────────────────────────
# INTERVIEW TALKING POINT: SameSite=None is required when API and UI are on
# different origins (api.company.com vs app.company.com). SameSite=Strict
# only works on the same registrable domain — a common auth bug in cross-origin
# deployments.
CORS_ALLOWED_ORIGINS = os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
CORS_ALLOW_CREDENTIALS = True
