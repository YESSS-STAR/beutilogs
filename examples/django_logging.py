"""Run with python examples/django_logging.py runserver after installing Django."""
import sys

from django.conf import settings
from django.core.management import execute_from_command_line
from django.urls import path


def demo(request):
    raise ValueError("Example failure")


urlpatterns = [path("", demo)]

if __name__ == "__main__":
    settings.configure(
        DEBUG=False,
        ALLOWED_HOSTS=["localhost", "127.0.0.1"],
        ROOT_URLCONF=__name__,
        LOGGING={
            "version": 1,
            "disable_existing_loggers": False,
            "handlers": {"beutilogs": {"()": "beutilogs.BeutilogsHandler",
                                       "path": "beutilogs.jsonl", "console": False}},
            "loggers": {"django.request": {"handlers": ["beutilogs"], "level": "ERROR"}},
        },
    )
    execute_from_command_line(sys.argv)
