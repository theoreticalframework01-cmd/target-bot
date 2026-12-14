"""PostgreSQL test settings with isolated Platform Owner bootstrap."""

import os

from .settings import *  # noqa: F403

ISOLATED_POSTGRES_OWNER_TESTS = True
TEST_RUNNER = "tests.postgres_test_runner.PostgreSQLOwnerTestRunner"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "recruitment_dev"),
        "USER": os.environ.get("POSTGRES_USER", ""),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", ""),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "TEST": {
            "NAME": os.environ.get("POSTGRES_TEST_DB", "test_target_hr"),
        },
    },
}
