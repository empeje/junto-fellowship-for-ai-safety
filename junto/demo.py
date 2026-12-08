from .settings import *  # noqa: F403
from .settings import BASE_DIR

DATABASES = {
    "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "demo.sqlite3"}
}
