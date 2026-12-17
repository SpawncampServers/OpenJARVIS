"""Tests for speech configuration."""

from jarvis.core.config import SpeechConfig, JARVISConfig


def test_speech_config_defaults():
    cfg = SpeechConfig()
    assert cfg.backend == "auto"
    assert cfg.model == "base"
    assert cfg.language == ""
    assert cfg.device == "auto"
    assert cfg.compute_type == "float16"


def test_jarvis_config_has_speech():
    cfg = JARVISConfig()
    assert hasattr(cfg, "speech")
    assert isinstance(cfg.speech, SpeechConfig)
    assert cfg.speech.backend == "auto"


def test_jarvis_system_has_speech_backend():
    """JARVISSystem has a speech_backend attribute."""
    from jarvis.system import JARVISSystem

    assert "speech_backend" in JARVISSystem.__dataclass_fields__
