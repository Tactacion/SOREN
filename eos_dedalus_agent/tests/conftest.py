"""Test helpers for eos_dedalus_agent.

``settings.py`` creates ``output/`` and ``uploads/`` next to itself and runs
``load_dotenv()`` at import time. To keep the repo clean and the environment
controlled, each test loads an unmodified *copy* of settings.py from a temp
directory, so BASE_DIR, and every directory it creates, is that temp directory.
"""
import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

AGENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT))

ENV_VARS = ["ANTHROPIC_API_KEY", "ELEVENLABS_API_KEY", "ELEVEN_API_KEY", "DEDALUS_API_KEY", "LOG_LEVEL", "DEBUG"]


@pytest.fixture
def load_settings(tmp_path, monkeypatch):
    for var in ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.chdir(tmp_path)
    shutil.copy(AGENT / "settings.py", tmp_path / "settings.py")

    def _load(**env):
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        spec = importlib.util.spec_from_file_location("settings_under_test", tmp_path / "settings.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    return _load
