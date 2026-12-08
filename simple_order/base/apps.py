from django.apps import AppConfig


class BaseConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'simple_order.base'

    def ready(self):
        from simple_order.base import signals  # noqa: F401 (connect signal receivers)
