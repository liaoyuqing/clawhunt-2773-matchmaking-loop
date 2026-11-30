"""Runtime configuration.

All tunables are read from environment variables only. No credentials, hostnames
or ports are hard-coded here: an empty value means "feature not configured".
"""
from __future__ import annotations

import os


def _env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return default if value is None else value


class Settings:
    """Environment-driven settings (read lazily on each access)."""

    @property
    def room_booking_base_url(self) -> str:
        """Meeting-room booking upstream base URL (S3-RES external dependency)."""
        return _env("ROOM_BOOKING_BASE_URL")

    @property
    def room_booking_timeout_seconds(self) -> float:
        try:
            return float(_env("ROOM_BOOKING_TIMEOUT_SECONDS", "3"))
        except ValueError:
            return 3.0

    @property
    def enable_test_endpoints(self) -> bool:
        """Test-only /_test/* helpers are mounted only when explicitly enabled.

        Default off so a production deployment exposes no destructive reset/seed
        endpoint. Must be set to "true" for the local test suite / E2E only.
        """
        return _env("ENABLE_TEST_ENDPOINTS", "false").lower() in ("1", "true", "yes", "on")

    @property
    def room_booking_mode(self) -> str:
        """auto -> call upstream when configured, else local stub; stub -> force stub."""
        return _env("ROOM_BOOKING_MODE", "auto").lower()


settings = Settings()
