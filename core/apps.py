from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "core"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        # Only instrument when running as a real server, not during migrations
        import sys
        if "migrate" not in sys.argv and "makemigrations" not in sys.argv:
            from core.tracing import configure_tracing
            configure_tracing()
