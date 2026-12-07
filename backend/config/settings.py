import os
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-secret-before-use")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
DJANGO_ENV = os.getenv("DJANGO_ENV", "development").lower()
ALLOWED_HOSTS = [x.strip() for x in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if x.strip()]
if DJANGO_ENV == "production":
    from django.core.exceptions import ImproperlyConfigured
    if DEBUG:
        raise ImproperlyConfigured("DEBUG must be false in production.")
    if not SECRET_KEY or SECRET_KEY == "dev-only-change-this-secret-before-use":
        raise ImproperlyConfigured("A unique SECRET_KEY must be configured in production.")
    if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured("ALLOWED_HOSTS must contain explicit production hostnames.")
    if any(origin == "*" or "localhost" in origin or "127.0.0.1" in origin for origin in [x.strip() for x in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if x.strip()]):
        raise ImproperlyConfigured("CORS_ALLOWED_ORIGINS must contain only production frontend origins.")
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "corsheaders", "rest_framework", "accounts", "documents", "processing"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "corsheaders.middleware.CorsMiddleware", "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware"]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND":"django.template.backends.django.DjangoTemplates","DIRS":[],"APP_DIRS":True,"OPTIONS":{"context_processors":["django.template.context_processors.request","django.contrib.auth.context_processors.auth","django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://clara_app:change-this-local-password@localhost:5432/clara")
def parse_database_url(url):
    from urllib.parse import urlparse, unquote
    p = urlparse(url.replace("postgresql+psycopg://", "postgresql://", 1))
    return {"ENGINE":"django.db.backends.postgresql","NAME":p.path.lstrip("/"),"USER":unquote(p.username or ""),"PASSWORD":unquote(p.password or ""),"HOST":p.hostname or "localhost","PORT":p.port or 5432,"CONN_MAX_AGE":60,"OPTIONS":{"connect_timeout":5}}
DATABASES = {"default": parse_database_url(DATABASE_URL)}
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CORS_ALLOWED_ORIGINS = [x.strip() for x in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if x.strip()]
CORS_ALLOW_CREDENTIALS = True
REST_FRAMEWORK = {"DEFAULT_AUTHENTICATION_CLASSES": ["accounts.authentication.CLARAJWTAuthentication"], "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"], "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"], "DEFAULT_SCHEMA_CLASS": "rest_framework.schemas.openapi.AutoSchema", "DEFAULT_THROTTLE_RATES": {"guest_ai": "5/hour", "authenticated_processing": "30/hour", "bulk_submit": "5/hour", "bulk_retry": "20/hour", "auth_login": "10/hour", "auth_register": "5/hour", "auth_refresh": "30/hour", "auth_logout": "30/hour", "billing_checkout": "5/hour", "billing_portal": "10/hour", "document_write": "60/hour", "document_history": "120/hour", "processing_read": "120/minute", "bulk_read": "60/hour", "dependency_health": "30/minute"}}
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "30"))
REFRESH_TOKEN_DAYS = int(os.getenv("REFRESH_TOKEN_DAYS", "7"))
MAX_PROCESSING_INPUT_CHARACTERS = int(os.getenv("MAX_PROCESSING_INPUT_CHARACTERS", "200000"))
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": os.getenv("CLARA_CACHE_URL", "redis://localhost:6379/1"), "KEY_PREFIX": "clara"}}
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL")
CLAUDE_TIMEOUT_SECONDS = float(os.getenv("CLAUDE_TIMEOUT_SECONDS", "180"))
CLAUDE_MAX_TOKENS = int(os.getenv("CLAUDE_MAX_TOKENS", "8192"))
if DJANGO_ENV == "production":
    required_runtime_settings = ("DATABASE_URL", "REDIS_URL", "CLARA_CACHE_URL", "CLAUDE_API_KEY", "CLAUDE_MODEL")
    missing_runtime_settings = [name for name in required_runtime_settings if not os.getenv(name)]
    if missing_runtime_settings:
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured("Missing production settings: " + ", ".join(missing_runtime_settings))
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_RESULT_SERIALIZER = "json"

# Uploaded source files are stored outside the public web root.
MEDIA_ROOT = os.getenv('CLARA_MEDIA_ROOT', str(BASE_DIR / 'media'))
MEDIA_URL = '/media/'
DATA_UPLOAD_MAX_MEMORY_SIZE = 220 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024

if DJANGO_ENV == "production":
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

PADDLE_ENVIRONMENT = os.getenv("PADDLE_ENVIRONMENT", "sandbox").lower()
PADDLE_API_KEY = os.getenv("PADDLE_API_KEY")
PADDLE_WEBHOOK_SECRET = os.getenv("PADDLE_WEBHOOK_SECRET")
PADDLE_CLIENT_TOKEN = os.getenv("PADDLE_CLIENT_TOKEN")
PADDLE_PRICE_PRO_MONTHLY = os.getenv("PADDLE_PRICE_PRO_MONTHLY")
PADDLE_PRICE_PRO_ANNUAL = os.getenv("PADDLE_PRICE_PRO_ANNUAL")
PADDLE_PRICE_PLUS_MONTHLY = os.getenv("PADDLE_PRICE_PLUS_MONTHLY")
PADDLE_PRICE_PLUS_ANNUAL = os.getenv("PADDLE_PRICE_PLUS_ANNUAL")
# Plus remains unavailable until the owner approves explicit higher limits.
CLARA_PLUS_WORD_LIMIT = int(os.getenv("CLARA_PLUS_WORD_LIMIT", "0"))
CLARA_PLUS_BULK_WORD_LIMIT = int(os.getenv("CLARA_PLUS_BULK_WORD_LIMIT", "0"))
PADDLE_CHECKOUT_ALLOWED_HOSTS = [host.strip().lower() for host in os.getenv("PADDLE_CHECKOUT_ALLOWED_HOSTS", "").split(",") if host.strip()]

if PADDLE_ENVIRONMENT not in {"sandbox", "production"}:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured("PADDLE_ENVIRONMENT must be sandbox or production.")

# Bound multipart parsing before application-level per-file and batch validation.
DATA_UPLOAD_MAX_MEMORY_SIZE = 220 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 100
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000
X_FRAME_OPTIONS = "DENY"
