"""Error handlers: every status must show its own, translated copy."""

from __future__ import annotations

from django.test import RequestFactory
from django.utils import translation

from portfolio import views

from .factories import SiteTestCase


class ErrorHandlerTests(SiteTestCase):
    def setUp(self):
        super().setUp()
        self.factory = RequestFactory()

    def _request(self, language: str = "en"):
        request = self.factory.get("/broken/", HTTP_HOST="testserver")
        request.LANGUAGE_CODE = language
        return request

    def test_404_handler(self):
        response = views.error_404(self._request())
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)
        self.assertContains(response, "does not exist", status_code=404)

    def test_403_handler(self):
        response = views.error_403(self._request())
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)

    def test_400_handler_has_its_own_copy(self):
        response = views.error_400(self._request())
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Bad request", status_code=400)
        self.assertNotContains(response, "Page not found", status_code=400)

    def test_500_handler(self):
        response = views.error_500(self._request())
        self.assertEqual(response.status_code, 500)
        self.assertContains(response, "Something went wrong", status_code=500)

    def test_persian_400_handler(self):
        with translation.override("fa"):
            response = views.error_400(self._request("fa"))
            self.assertEqual(response.status_code, 400)
            self.assertContains(response, "درخواست نامعتبر", status_code=400)
            self.assertNotContains(response, "صفحه پیدا نشد", status_code=400)

    def test_persian_403_and_500_handlers(self):
        with translation.override("fa"):
            forbidden = views.error_403(self._request("fa"))
            self.assertContains(forbidden, "دسترسی غیرمجاز", status_code=403)
            server_error = views.error_500(self._request("fa"))
            self.assertContains(server_error, "خطایی رخ داد", status_code=500)

    def test_persian_404_handler(self):
        with translation.override("fa"):
            response = views.error_404(self._request("fa"))
            self.assertContains(response, "صفحه پیدا نشد", status_code=404)

    def test_persian_error_pages_are_right_to_left(self):
        """The error handlers must not override the request's direction."""
        with translation.override("fa"):
            for handler, status in (
                (views.error_400, 400),
                (views.error_403, 403),
                (views.error_404, 404),
                (views.error_500, 500),
            ):
                with self.subTest(handler=handler.__name__):
                    response = handler(self._request("fa"))
                    self.assertEqual(response.status_code, status)
                    self.assertContains(response, 'dir="rtl"', status_code=status)
                    self.assertContains(response, 'lang="fa"', status_code=status)

    def test_client_400_for_disallowed_host(self):
        response = self.client.get("/", HTTP_HOST="not-allowed.example")
        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "400.html")
