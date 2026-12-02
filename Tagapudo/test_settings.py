from .settings import *

# isolated temp db for automated tests
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Prevent automated tests from uploading files to Supabase
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.InMemoryStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

# for testing custom error pages
DEBUG = False

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "testserver",
]

# pass hashing speed for automated tests
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]