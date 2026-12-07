from .test_settings import *

import os
import dj_database_url

from dotenv import dotenv_values
from django.core.exceptions import ImproperlyConfigured


test_env = dotenv_values(BASE_DIR / ".env.test")

TEST_DATABASE_URL = test_env.get("TEST_DATABASE_URL")

if not TEST_DATABASE_URL:
    raise ImproperlyConfigured(
        "TEST_DATABASE_URL is missing from .env.test."
    )

# PostgreSQL testing configuration
test_database = dj_database_url.parse(
    TEST_DATABASE_URL,
    conn_max_age=0,
    ssl_require=True,
)

# Database isolation safeguards
EXPECTED_TEST_USER = "postgres.qsddvhfskguzwbrpxqgf"

if test_database["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured(
        "Concurrency tests require PostgreSQL."
    )

if test_database["USER"] != EXPECTED_TEST_USER:
    raise ImproperlyConfigured(
        "Connection rejected: incorrect testing project."
    )

if test_database["HOST"] != (
    "aws-0-ap-northeast-1.pooler.supabase.com"
):
    raise ImproperlyConfigured(
        "Connection rejected: incorrect testing database host."
    )

if str(test_database["PORT"]) != "5432":
    raise ImproperlyConfigured(
        "Concurrency tests require the session pooler."
    )

if test_database["NAME"] != "postgres":
    raise ImproperlyConfigured(
        "Unexpected testing database name."
    )

# Dedicated temporary test database
test_database["TEST"] = {
    "NAME": "test_tagapudo_concurrency",
}

DATABASES = {
    "default": test_database,
}