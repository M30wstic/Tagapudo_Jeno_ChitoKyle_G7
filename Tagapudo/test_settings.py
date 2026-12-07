from .settings import *


# --------------------------------------------------
# Isolated temporary database
# --------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}


# --------------------------------------------------
# Isolated file storage
# --------------------------------------------------

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.InMemoryStorage",
    },
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
        ),
    },
}


# --------------------------------------------------
# Error page testing
# --------------------------------------------------

DEBUG = False

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "testserver",
]


# --------------------------------------------------
# Disable production HTTPS enforcement for tests
# --------------------------------------------------

SECURE_SSL_REDIRECT = False

SECURE_PROXY_SSL_HEADER = None

SESSION_COOKIE_SECURE = False

CSRF_COOKIE_SECURE = False

SECURE_HSTS_SECONDS = 0


# --------------------------------------------------
# Prevent real email delivery during tests
# --------------------------------------------------

MAILERS = {
    "default": {
        "BACKEND": (
            "django.core.mail.backends.locmem.EmailBackend"
        ),
    },
}


# --------------------------------------------------
# Faster password hashing for automated tests
# --------------------------------------------------

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]