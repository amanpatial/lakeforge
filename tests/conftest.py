"""Shared pytest fixtures for the data platform test suite.

Fixtures defined here are available to every test without importing.
"""

from __future__ import annotations

import pytest

from data_platform.config import Settings, get_settings


@pytest.fixture(scope="session")
def settings() -> Settings:
    """The platform configuration, loaded once for the whole test session."""
    return get_settings()
