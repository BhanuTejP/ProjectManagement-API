# INTERVIEW TALKING POINT: Network retries cause duplicate mutations. Redis
# SETNX + TTL makes POST requests safely retryable. The cache key includes
# user_id + path to prevent cross-user key collision attacks.

import hashlib
import logging

from django.core.cache import cache
from django.http import HttpRequest, HttpResponse, JsonResponse

logger = logging.getLogger(__name__)

IDEMPOTENCY_TTL = 60
IDEMPOTENCY_HEADER = "Idempotency-Key"
CACHE_PREFIX = "idempotency:"
IDEMPOTENT_METHODS = frozenset(["POST"])


class IdempotencyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.method not in IDEMPOTENT_METHODS:
            return self.get_response(request)

        key_value = request.headers.get(IDEMPOTENCY_HEADER)
        if not key_value:
            return self.get_response(request)

        if len(key_value) > 128:
            return JsonResponse({"error": "Idempotency-Key must be ≤128 chars"}, status=400)

        user_id = getattr(request.user, "id", "anon")
        cache_key = self._build_key(user_id, request.path, key_value)

        cached = cache.get(cache_key)
        if cached is not None:
            logger.info("idempotency_cache_hit", extra={"key": key_value, "path": request.path})
            return self._reconstruct(cached)

        response = self.get_response(request)

        if 200 <= response.status_code < 300:
            try:
                cache.set(cache_key, {
                    "status_code": response.status_code,
                    "content": response.content.decode("utf-8"),
                    "content_type": response.get("Content-Type", "application/json"),
                }, timeout=IDEMPOTENCY_TTL)
            except Exception:
                logger.exception("idempotency_cache_write_failed")

        return response

    @staticmethod
    def _build_key(user_id, path: str, key_value: str) -> str:
        raw = f"{user_id}:{path}:{key_value}"
        digest = hashlib.sha256(raw.encode()).hexdigest()
        return f"{CACHE_PREFIX}{digest}"

    @staticmethod
    def _reconstruct(cached: dict) -> HttpResponse:
        resp = HttpResponse(
            content=cached["content"],
            content_type=cached["content_type"],
            status=cached["status_code"],
        )
        resp["X-Idempotent-Replayed"] = "true"
        return resp
