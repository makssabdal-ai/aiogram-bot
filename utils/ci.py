"""Configuration guard for an isolated CI startup check."""
from os import getenv
from urllib.parse import urlsplit

# Synthetic value that passes aiogram's format validation; never sent over the network.
CHECK_TOKEN = "123456789:CI_TEST_ONLY_NOT_A_REAL_TELEGRAM_TOKEN"


def check_database_url() -> str:
    """Reject production DSNs and use only a dedicated local test database."""
    value = getenv("TEST_DATABASE_URL", "")
    try:
        parsed = urlsplit(value)
        valid = (
            parsed.scheme in {"postgresql", "postgres"}
            and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
            and parsed.path == "/bot_ci"
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        valid = False
    if not valid:
        raise SystemExit("Startup check requires TEST_DATABASE_URL to point to a local bot_ci database")
    return value