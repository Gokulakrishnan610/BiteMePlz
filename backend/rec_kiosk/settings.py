"""
REC Food (Rajalakshmi Engineering College) settings.

Everything that differs between a laptop and the server comes from the
environment / backend/.env (see .env.example). With DEBUG off, a missing
SECRET_KEY or JWT_SECRET stops the app instead of silently using a
well-known default.
"""
import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from decouple import Csv, config

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = config('DEBUG', default=False, cast=bool)

SECRET_KEY = config('SECRET_KEY', default='')
JWT_SECRET = config('JWT_SECRET', default='')
if not DEBUG and (len(SECRET_KEY) < 32 or len(JWT_SECRET) < 32):
    raise RuntimeError('SECRET_KEY and JWT_SECRET (32+ chars each) must be set when DEBUG is off')
if DEBUG:
    SECRET_KEY = SECRET_KEY or 'dev-only-not-secret-' + 'x' * 32
    JWT_SECRET = JWT_SECRET or 'dev-only-jwt-not-secret-' + 'x' * 32

ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1', cast=Csv())

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'django_extensions',
    'api',
    'startup.apps.StartupConfig',
    'django_celery_beat',
]

MIDDLEWARE = [
    'api.middleware.DatabaseConnectionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'rec_kiosk.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# The API runs under gunicorn (WSGI, threads). Live updates (SSE) run in a
# separate small async server: rec_kiosk/sse_app.py.
WSGI_APPLICATION = 'rec_kiosk.wsgi.application'

# ---------------------------------------------------------------- database
DATABASE_URL = config('DATABASE_URL', default='')
if DATABASE_URL:
    DATABASES = {
        'default': dj_database_url.parse(
            DATABASE_URL,
            # Re-use connections for a minute (one per gunicorn thread); health-checked.
            conn_max_age=config('DB_CONN_MAX_AGE', default=60, cast=int),
            conn_health_checks=True,
            ssl_require=config('DB_SSL', default=False, cast=bool),
        )
    }
    DATABASES['default'].setdefault('OPTIONS', {})
    DATABASES['default']['OPTIONS'].update({
        'connect_timeout': 5,
        'application_name': config('DB_APP_NAME', default='bitemeplz'),
    })
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.path.join(BASE_DIR, 'db.sqlite3'),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True
APPEND_SLASH = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTH_USER_MODEL = 'api.User'

# ---------------------------------------------------------------- redis / cache
REDIS_URL = config('REDIS_URL', default='redis://127.0.0.1:6379/0')
CELERY_BROKER_URL = config('CELERY_BROKER_URL', default=REDIS_URL)
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND', default=REDIS_URL)
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
CELERY_RESULT_EXPIRES = 3600
CELERY_TASK_IGNORE_RESULT = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_SOFT_TIME_LIMIT = 120
CELERY_TASK_TIME_LIMIT = 180

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': config('CACHE_URL', default=REDIS_URL),
        'KEY_PREFIX': 'bite',
        'TIMEOUT': 300,
    }
} if not DEBUG or config('USE_REDIS_CACHE', default=False, cast=bool) else {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}
}

# Kept only so old code paths that import channels keep working; the app no
# longer serves WebSockets (live updates use SSE + Redis pub/sub).
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {'hosts': [REDIS_URL]},
    }
}

# ---------------------------------------------------------------- static & media
STATIC_URL = '/static/'
STATIC_ROOT = config('STATIC_ROOT', default=os.path.join(BASE_DIR, 'staticfiles'))
MEDIA_URL = '/media/'
MEDIA_ROOT = config('MEDIA_ROOT', default=os.path.join(BASE_DIR, 'media'))

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

AZURE_STORAGE_CONNECTION_STRING = config('AZURE_STORAGE_CONNECTION_STRING', default='')
AZURE_STORAGE_CONTAINER = config('AZURE_STORAGE_CONTAINER', default='media')
if AZURE_STORAGE_CONNECTION_STRING:
    STORAGES['default'] = {'BACKEND': 'storages.backends.azure_storage.AzureStorage'}
    AZURE_CONNECTION_STRING = AZURE_STORAGE_CONNECTION_STRING
    AZURE_CONTAINER = AZURE_STORAGE_CONTAINER
    AZURE_OVERWRITE_FILES = False
    MEDIA_URL = f'https://{config("AZURE_STORAGE_ACCOUNT_NAME", default="")}.blob.core.windows.net/{AZURE_STORAGE_CONTAINER}/'
else:
    for sub in ('uploads', 'shops', 'products'):
        try:
            os.makedirs(os.path.join(MEDIA_ROOT, sub), exist_ok=True)
        except OSError:
            pass

FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# ---------------------------------------------------------------- CORS / CSRF
CORS_ALLOWED_ORIGINS = config('CORS_ALLOWED_ORIGINS', default='http://localhost:5173,http://127.0.0.1:5173', cast=Csv())
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_METHODS = ['DELETE', 'GET', 'OPTIONS', 'PATCH', 'POST', 'PUT']
CORS_ALLOW_HEADERS = [
    'accept', 'accept-encoding', 'authorization', 'content-type', 'dnt', 'origin',
    'user-agent', 'x-csrftoken', 'x-requested-with', 'x-parent-session-id',
    'cache-control', 'pragma',
]
CORS_PREFLIGHT_MAX_AGE = 86400
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', default=','.join(CORS_ALLOWED_ORIGINS), cast=Csv())

# ---------------------------------------------------------------- REST / JWT
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'api.authentication.ParentSessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 24,
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    # Whole campus can share one public IP, so per-IP (anon) limits stay high;
    # per-user and per-account limits do the real protection.
    'DEFAULT_THROTTLE_RATES': {
        'anon': config('THROTTLE_ANON', default='3000/minute'),
        'user': config('THROTTLE_USER', default='300/minute'),
        'auth_ip': config('THROTTLE_AUTH_IP', default='1500/minute'),
        'account': config('THROTTLE_ACCOUNT', default='10/minute'),
    },
    'NUM_PROXIES': 1,
    'UNAUTHENTICATED_USER': None,
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': JWT_SECRET,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
}

# ---------------------------------------------------------------- email
EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='smtp-relay.brevo.com')
EMAIL_PORT = config('EMAIL_PORT', cast=int, default=587)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', cast=bool, default=True)
EMAIL_USE_SSL = config('EMAIL_USE_SSL', cast=bool, default=False)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='no-reply@localhost')
SERVER_EMAIL = config('SERVER_EMAIL', default=DEFAULT_FROM_EMAIL)
BREVO_API_KEY = config('BREVO_API_KEY', default=None)

# ---------------------------------------------------------------- payments
RAZORPAY_KEY_ID = config('RAZORPAY_KEY_ID', default='')
RAZORPAY_KEY_SECRET = config('RAZORPAY_KEY_SECRET', default='')

# PayU — server callbacks (surl/furl/webhook) use PAYU_BACKEND_URL.
PAYU_MERCHANT_KEY = config('PAYU_MERCHANT_KEY', default='')
PAYU_MERCHANT_SALT = config('PAYU_MERCHANT_SALT', default='')
PAYU_VERIFICATION_SALT = config('PAYU_VERIFICATION_SALT', default='')
PAYU_ENV = config('PAYU_ENV', default='PROD')
PAYU_BASE_URL = config('PAYU_BASE_URL', default='https://secure.payu.in/_payment')
PAYU_BACKEND_URL = config('PAYU_BACKEND_URL', default='http://localhost:8000')
_payu_backend_base = PAYU_BACKEND_URL.rstrip('/')
PAYU_SUCCESS_URL = config('PAYU_SUCCESS_URL', default=f'{_payu_backend_base}/api/orders/payu/success/')
PAYU_FAILURE_URL = config('PAYU_FAILURE_URL', default=f'{_payu_backend_base}/api/orders/payu/failure/')
PAYU_WEBHOOK_URL = config('PAYU_WEBHOOK_URL', default=f'{_payu_backend_base}/api/orders/payu/webhook/')
FRONTEND_URL = config('FRONTEND_URL', default='http://localhost:5173')

# ---------------------------------------------------------------- security
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
# nginx terminates HTTPS and sets X-Forwarded-Proto
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = False

# ---------------------------------------------------------------- logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'plain': {'format': '%(asctime)s %(levelname)s %(name)s: %(message)s'}},
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'plain'}},
    'root': {'handlers': ['console'], 'level': config('LOG_LEVEL', default='INFO')},
    'loggers': {
        'django.request': {'level': 'WARNING'},
        'django.db.backends': {'level': 'WARNING'},
    },
}
