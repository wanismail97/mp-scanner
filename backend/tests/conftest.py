"""Test configuration.

Unit tests need nothing external. Integration tests (tests/integration) need PostgreSQL and
Valkey; set MPS_TEST_DATABASE_URL / MPS_TEST_VALKEY_URL or use the defaults below.
"""

import os

os.environ.setdefault(
    "MPS_DATABASE_URL",
    os.environ.get(
        "MPS_TEST_DATABASE_URL", "postgresql+asyncpg://postgres@localhost:5432/mpscanner_test"
    ),
)
os.environ.setdefault(
    "MPS_VALKEY_URL", os.environ.get("MPS_TEST_VALKEY_URL", "valkey://localhost:6379/15")
)
os.environ.setdefault("MPS_QUEUE_PREFIX", "mps-test")
os.environ.setdefault("MPS_LOG_JSON", "false")
os.environ.setdefault("MPS_LOG_LEVEL", "WARNING")
os.environ.setdefault("MPS_RETRY_BASE_SECONDS", "0.05")
os.environ.setdefault("MPS_RETRY_MAX_SECONDS", "0.2")
os.environ.setdefault("MPS_CANCEL_POLL_SECONDS", "0.05")
os.environ.setdefault("MPS_CONCURRENCY_RETRY_SECONDS", "0.05")
os.environ.setdefault("MPS_AUTH_SECRET_KEY", "test-secret-key-for-automated-tests-only")
