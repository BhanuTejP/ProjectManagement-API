# INTERVIEW TALKING POINT: One middleware applies the full OWASP header stack
# centrally. CSP makes stored XSS payloads inert — even if an attacker injects
# a script tag, the browser refuses to execute it. Start in report-only mode
# to collect violations before enforcing.

from django.conf import settings
from django.http import HttpRequest, HttpResponse


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        self._apply(response)
        return response

    def _apply(self, response: HttpResponse) -> None:
        is_prod = not settings.DEBUG

        # HSTS — 2 years, preload-eligible
        if is_prod:
            response["Strict-Transport-Security"] = (
                "max-age=63072000; includeSubDomains; preload"
            )

        # Clickjacking — belt-and-suspenders with frame-ancestors in CSP
        response["X-Frame-Options"] = "DENY"

        # Prevent MIME-type sniffing attacks
        response["X-Content-Type-Options"] = "nosniff"

        # CSP
        script_src = "'self' 'unsafe-eval'" if settings.DEBUG else "'self'"
        csp = "; ".join([
            "default-src 'self'",
            f"script-src {script_src}",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: blob:",
            "font-src 'self'",
            "connect-src 'self'",
            "frame-ancestors 'none'",
            "form-action 'self'",
            "base-uri 'self'",
            "object-src 'none'",
        ])
        response["Content-Security-Policy"] = csp
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        response["Cross-Origin-Opener-Policy"] = "same-origin"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
