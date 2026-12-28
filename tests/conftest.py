from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.helpers import make_settings, run_app  # noqa: E402


@pytest.fixture
def settings_factory(tmp_path):
    def _make(**overrides):
        return make_settings(tmp_path, **overrides)

    return _make


@pytest.fixture
def app_runner():
    return run_app


@pytest.fixture
def client(settings_factory):
    settings = settings_factory()
    with run_app(settings) as (client, app):
        yield client
