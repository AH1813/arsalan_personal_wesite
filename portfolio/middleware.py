"""Response headers that keep the public site safe in production.

The public templates ship no inline JavaScript at all (the theme bootstrap is a
small file in ``static/js``), so a strict ``script-src 'self'`` works without
nonces or hashes.  Django Admin is skipped on purpose: its own templates rely
on inline scripts and styles, and it is already protected by authentication,
``X-Frame-Options: DENY`` and ``X-Content-Type-Options: nosniff``.
"""

from __future__ import annotations

from django.conf import settings
from django.urls import NoReverseMatch, reverse


class SecurityHeadersMiddleware:
    """Add ``Content-Security-Policy`` and ``Permissions-Policy`` headers."""

    def __init__(self, get_response):
        self.get_response = get_response
        self._admin_prefix: str | None = None

    def _admin_prefix_for_request(self) -> str:
        """Resolved once per worker; the admin prefix never changes at runtime."""
        if self._admin_prefix is None:
            try:
                self._admin_prefix = reverse("admin:index")
            except NoReverseMatch:  # pragma: no cover - admin not installed
                self._admin_prefix = ""
        return self._admin_prefix

    def __call__(self, request):
        response = self.get_response(request)

        if not getattr(settings, "SECURITY_HEADERS_ENABLED", True):
            return response

        admin_prefix = self._admin_prefix_for_request()
        if admin_prefix and request.path.startswith(admin_prefix):
            return response

        response.headers.setdefault(
            "Permissions-Policy", settings.PERMISSIONS_POLICY
        )

        if getattr(settings, "CSP_ENABLED", True):
            header = (
                "Content-Security-Policy-Report-Only"
                if getattr(settings, "CSP_REPORT_ONLY", False)
                else "Content-Security-Policy"
            )
            response.headers.setdefault(header, settings.CONTENT_SECURITY_POLICY)

        return response
