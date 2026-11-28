"""Root URL configuration.

English lives at the root (``/projects/``) and Persian under ``/fa/``
(``/fa/projects/``).  Django's ``i18n_patterns`` keeps the language in the URL,
which preserves the visitor's choice while navigating and gives every
translation a crawlable, canonical address.
"""

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from portfolio import views as portfolio_views

admin.site.site_header = "ARSALAN Studio"
admin.site.site_title = "ARSALAN Studio"
admin.site.index_title = "Website content"

handler400 = "portfolio.views.error_400"
handler403 = "portfolio.views.error_403"
handler404 = "portfolio.views.error_404"
handler500 = "portfolio.views.error_500"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("robots.txt", portfolio_views.robots_txt, name="robots_txt"),
    path("sitemap.xml", portfolio_views.sitemap_xml, name="sitemap"),
]

urlpatterns += i18n_patterns(
    path("", include("portfolio.urls")),
    prefix_default_language=False,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
