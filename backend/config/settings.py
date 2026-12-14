import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
load_dotenv(PROJECT_ROOT / ".env")


def _environment_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ImproperlyConfigured(f"{name} must be a boolean value.")


def _environment_positive_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError as error:
        raise ImproperlyConfigured(f"{name} must be a positive integer.") from error
    if parsed <= 0:
        raise ImproperlyConfigured(f"{name} must be a positive integer.")
    return parsed


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY in the environment.")

DJANGO_ENV = os.environ.get("DJANGO_ENV", "development").strip().lower()
if DJANGO_ENV not in {"development", "production"}:
    raise ImproperlyConfigured("DJANGO_ENV must be 'development' or 'production'.")

DEBUG = _environment_bool("DJANGO_DEBUG", False)
if DJANGO_ENV == "production" and DEBUG:
    raise ImproperlyConfigured("DJANGO_DEBUG must be False when DJANGO_ENV is production.")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
    if host.strip()
]
if DJANGO_ENV == "production" and not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Set DJANGO_ALLOWED_HOSTS when DJANGO_ENV is production.")

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
if DJANGO_ENV == "development":
    CSRF_TRUSTED_ORIGINS = list(
        dict.fromkeys(
            [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                *CSRF_TRUSTED_ORIGINS,
            ]
        )
    )
if any(origin == "*" or origin.endswith("*") for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS does not allow wildcard origins."
    )

if DJANGO_ENV == "production":
    owner_id_value = os.environ.get("PLATFORM_OWNER_USER_ID", "").strip()
    if not owner_id_value:
        raise ImproperlyConfigured(
            "Set PLATFORM_OWNER_USER_ID to the existing authorized Owner user ID."
        )
else:
    owner_id_value = os.environ.get("PLATFORM_OWNER_USER_ID", "1").strip()
try:
    PLATFORM_OWNER_USER_ID = int(owner_id_value)
except ValueError as error:
    raise ImproperlyConfigured(
        "PLATFORM_OWNER_USER_ID must be a positive integer."
    ) from error
if PLATFORM_OWNER_USER_ID <= 0:
    raise ImproperlyConfigured(
        "PLATFORM_OWNER_USER_ID must be a positive integer."
    )

if DJANGO_ENV == "production":
    required_database_settings = (
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_HOST",
    )
    missing_database_settings = [
        name for name in required_database_settings if not os.environ.get(name, "").strip()
    ]
    if missing_database_settings:
        missing = ", ".join(missing_database_settings)
        raise ImproperlyConfigured(
            f"Set {missing} when DJANGO_ENV is production."
        )

if DJANGO_ENV == "production":
    try:
        SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "31536000"))
    except ValueError as error:
        raise ImproperlyConfigured("DJANGO_HSTS_SECONDS must be a positive integer.") from error
    if SECURE_HSTS_SECONDS <= 0:
        raise ImproperlyConfigured("DJANGO_HSTS_SECONDS must be a positive integer.")

    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _environment_bool(
        "DJANGO_HSTS_INCLUDE_SUBDOMAINS",
        False,
    )
    SECURE_HSTS_PRELOAD = False
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    proxy_ssl_header = os.environ.get("DJANGO_SECURE_PROXY_SSL_HEADER", "").strip()
    if proxy_ssl_header:
        if not proxy_ssl_header.startswith("HTTP_") or not proxy_ssl_header.isidentifier():
            raise ImproperlyConfigured(
                "DJANGO_SECURE_PROXY_SSL_HEADER must be a WSGI HTTP_* header name."
            )
        SECURE_PROXY_SSL_HEADER = (proxy_ssl_header, "https")
else:
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False

SESSION_COOKIE_AGE = _environment_positive_int(
    "SESSION_COOKIE_AGE",
    14 * 24 * 60 * 60,
)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_SAVE_EVERY_REQUEST = False
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "apps.accounts.apps.AccountsConfig",
    "apps.organization.apps.OrganizationConfig",
    "apps.vacancies",
    "apps.applications",
    "apps.messaging",
    "apps.audit",
    "apps.api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
if DJANGO_ENV == "production":
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "recruitment_dev"),
        "USER": os.environ.get("POSTGRES_USER", "recruitment"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

try:
    APPLICATION_MEDIA_MAX_BYTES = int(os.environ.get("APPLICATION_MEDIA_MAX_BYTES", str(20 * 1024 * 1024)))
except ValueError as error:
    raise ImproperlyConfigured("APPLICATION_MEDIA_MAX_BYTES must be a positive integer.") from error
if APPLICATION_MEDIA_MAX_BYTES <= 0:
    raise ImproperlyConfigured("APPLICATION_MEDIA_MAX_BYTES must be a positive integer.")

APPLICATION_MEDIA_STORAGE_BACKEND = os.environ.get(
    "APPLICATION_MEDIA_STORAGE_BACKEND",
    "filesystem",
).strip().lower()
if APPLICATION_MEDIA_STORAGE_BACKEND not in {"filesystem", "s3"}:
    raise ImproperlyConfigured(
        "APPLICATION_MEDIA_STORAGE_BACKEND must be 'filesystem' or 's3'."
    )

media_root = Path(os.environ.get("MEDIA_ROOT", "media")).expanduser()
if not media_root.is_absolute():
    media_root = PROJECT_ROOT / media_root
MEDIA_ROOT = media_root.resolve()
FILE_UPLOAD_PERMISSIONS = 0o600
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o700
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(MEDIA_ROOT)},
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

if APPLICATION_MEDIA_STORAGE_BACKEND == "s3":
    bucket_name = os.environ.get("AWS_STORAGE_BUCKET_NAME", "").strip()
    if not bucket_name:
        raise ImproperlyConfigured(
            "Set AWS_STORAGE_BUCKET_NAME when APPLICATION_MEDIA_STORAGE_BACKEND is s3."
        )
    try:
        import storages.backends.s3  # noqa: F401
    except ImportError as error:
        raise ImproperlyConfigured(
            "Install the optional 's3' dependency group to use S3-compatible storage."
        ) from error

    s3_options = {
        "bucket_name": bucket_name,
        "endpoint_url": os.environ.get("AWS_S3_ENDPOINT_URL") or None,
        "region_name": os.environ.get("AWS_S3_REGION_NAME") or None,
        "access_key": os.environ.get("AWS_ACCESS_KEY_ID") or None,
        "secret_key": os.environ.get("AWS_SECRET_ACCESS_KEY") or None,
        "token": os.environ.get("AWS_SESSION_TOKEN") or None,
        "querystring_auth": False,
        "default_acl": None,
        "file_overwrite": False,
        "object_parameters": {"CacheControl": "private, no-store"},
    }
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": s3_options,
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "apps.api.authentication.SessionAuthenticationWithChallenge",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "web_submission": "10/hour",
    },
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
}

HR_WEB_PLATFORM_URL = os.environ.get("HR_WEB_PLATFORM_URL", "").strip()
