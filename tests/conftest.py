import os

import pytest

import config


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MODEL", "tts:test")
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "AUDIO_DIR", tmp_path / "audio")
    for name in ("TTS_CREDITS_PER_10K_CHARS", "ASR_CREDITS_PER_HOUR"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def voice_docs():
    """Text of the local model docs, which are kept out of the repo."""
    docs = "".join(p.read_text() for p in config.ROOT.glob(os.getenv("MODEL_DOCS") or "model-docs.md"))
    if not docs:
        pytest.skip("the model docs are kept out of the repo")
    return docs
