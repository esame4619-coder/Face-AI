"""Configuration regressions for the Hugging Face CPU worker entrypoint."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deploy" / "huggingface-space"))
sys.path.insert(0, str(ROOT / "backend"))

from space_worker import _configuration


def _set_required(monkeypatch):
    monkeypatch.setenv("GENERAL_AI_MANAGER_URL", "https://manager.example")
    monkeypatch.setenv("GENERAL_AI_WORKER_REGISTRATION_TOKEN", "registration-test")
    monkeypatch.setenv("GENERAL_AI_WORKER_API_KEY", "worker-test")
    monkeypatch.setenv("SPACE_ID", "owner/my-space")
    monkeypatch.delenv("WORKER_PUBLIC_URL", raising=False)
    monkeypatch.delenv("GENERAL_AI_WORKER_NAME", raising=False)
    monkeypatch.delenv("GENERAL_AI_WORKER_DAILY_JOBS", raising=False)


def test_configuration_derives_public_url_and_safe_worker_name(monkeypatch):
    _set_required(monkeypatch)

    manager, registration, api_key, public_url, name, daily_jobs = _configuration()

    assert manager == "https://manager.example"
    assert registration == "registration-test"
    assert api_key == "worker-test"
    assert public_url == "https://owner-my-space.hf.space"
    assert name == "hf-media-my-space"
    assert daily_jobs == 5


@pytest.mark.parametrize("manager_url", ["", "http://manager.example", "manager.example"])
def test_configuration_rejects_non_https_manager(monkeypatch, manager_url):
    _set_required(monkeypatch)
    monkeypatch.setenv("GENERAL_AI_MANAGER_URL", manager_url)

    with pytest.raises(RuntimeError, match="must be an HTTPS URL"):
        _configuration()


def test_configuration_requires_both_worker_credentials(monkeypatch):
    _set_required(monkeypatch)
    monkeypatch.delenv("GENERAL_AI_WORKER_API_KEY")

    with pytest.raises(RuntimeError, match="secrets are required"):
        _configuration()


def test_configuration_clamps_daily_quota_and_rejects_invalid_worker_name(monkeypatch):
    _set_required(monkeypatch)
    monkeypatch.setenv("GENERAL_AI_WORKER_DAILY_JOBS", "999999")
    assert _configuration()[-1] == 10000

    monkeypatch.setenv("GENERAL_AI_WORKER_NAME", "bad worker name")
    with pytest.raises(RuntimeError, match="WORKER_NAME is invalid"):
        _configuration()
