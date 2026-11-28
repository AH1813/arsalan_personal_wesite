from django.apps import AppConfig


class PortfolioConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "portfolio"
    verbose_name = "Website content"

    def ready(self):
        from . import checks  # noqa: F401  (registers system checks)
