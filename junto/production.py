import ipaddress
import os
import re
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

from .database import postgres_database
from .settings import *  # noqa: F403


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Set {name} in the production environment.")
    return value


def csv_values(value):
    return [item.strip() for item in value.split(",") if item.strip()]


def allowed_host(value):
    if value.startswith("[") and value.endswith("]"):
        try:
            return ipaddress.ip_address(value[1:-1]).version == 6
        except ValueError:
            return False
    labels = value.split(".")
    return len(value) <= 253 and all(
        re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
        for label in labels
    )


def trusted_origin(value):
    try:
        url = urlsplit(value)
        port = url.port
        hostname = url.hostname or ""
        host = f"[{hostname}]" if ":" in hostname else hostname
        return (
            url.scheme == "https" and allowed_host(host)
            and url.netloc.lower() == (f"{host}:{port}" if port else host).lower()
            and not url.path and not url.query and not url.fragment
        )
    except ValueError:
        return False


DEBUG = False
SECRET_KEY = required("JUNTO_SECRET_KEY")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("JUNTO_SECRET_KEY must be a distinct production secret of at least 50 characters.")

ALLOWED_HOSTS = csv_values(required("JUNTO_ALLOWED_HOSTS"))
if not ALLOWED_HOSTS or not all(map(allowed_host, ALLOWED_HOSTS)):
    raise ImproperlyConfigured("JUNTO_ALLOWED_HOSTS must list exact hostnames, without schemes or ports.")

CSRF_TRUSTED_ORIGINS = csv_values(os.environ.get("JUNTO_CSRF_TRUSTED_ORIGINS", ""))
if not all(map(trusted_origin, CSRF_TRUSTED_ORIGINS)):
    raise ImproperlyConfigured("JUNTO_CSRF_TRUSTED_ORIGINS must list exact HTTPS origins.")

DATABASES = {"default": postgres_database(required("DATABASE_URL"), verify_tls=True)}
DATABASES["default"].update(CONN_MAX_AGE=60, CONN_HEALTH_CHECKS=True)

MIDDLEWARE = [MIDDLEWARE[0], "whitenoise.middleware.WhiteNoiseMiddleware", *MIDDLEWARE[1:]]  # noqa: F405
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^health/(?:live|ready)/$"]
SECURE_HSTS_SECONDS = 3600
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
trust_proxy = os.environ.get("JUNTO_TRUST_PROXY", "0")
if trust_proxy not in ("0", "1"):
    raise ImproperlyConfigured("JUNTO_TRUST_PROXY must be 0 or 1.")
if trust_proxy == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"app": {"format": "{asctime} {levelname} {name} {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "app"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("JUNTO_SMTP_HOST", "localhost")
EMAIL_HOST_USER = os.environ.get("JUNTO_SMTP_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("JUNTO_SMTP_PASSWORD", "")
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.environ.get("JUNTO_FROM_EMAIL", "webmaster@localhost")
