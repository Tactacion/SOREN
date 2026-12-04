"""Unit tests for settings.py: env-var loading, defaults, directory setup and validation."""


def test_defaults_without_environment(load_settings, tmp_path):
    s = load_settings()
    assert s.ANTHROPIC_KEY is None and s.DEDALUS_API_KEY is None and s.ELEVENLABS_API_KEY is None
    assert s.LOG_LEVEL == "INFO" and s.DEBUG_MODE is False
    assert s.MANIM_QUALITY == "-ql" and s.MAX_RENDER_RETRIES == 3 and s.RENDER_TIMEOUT == 600
    assert s.BASE_DIR == tmp_path.resolve()


def test_import_creates_output_and_upload_dirs_but_not_media(load_settings, tmp_path):
    load_settings()
    assert (tmp_path / "output").is_dir() and (tmp_path / "uploads").is_dir()
    assert not (tmp_path / "media").exists()


def test_keys_are_read_from_environment(load_settings):
    s = load_settings(ANTHROPIC_API_KEY="a", ELEVENLABS_API_KEY="e", DEDALUS_API_KEY="d", LOG_LEVEL="DEBUG")
    assert (s.ANTHROPIC_KEY, s.ELEVENLABS_API_KEY, s.DEDALUS_API_KEY, s.LOG_LEVEL) == ("a", "e", "d", "DEBUG")


def test_eleven_api_key_is_accepted_as_an_alias(load_settings):
    assert load_settings(ELEVEN_API_KEY="alias").ELEVENLABS_API_KEY == "alias"
    assert load_settings(ELEVENLABS_API_KEY="main", ELEVEN_API_KEY="alias").ELEVENLABS_API_KEY == "main"


def test_debug_is_true_only_for_the_word_true(load_settings):
    assert load_settings(DEBUG="TRUE").DEBUG_MODE is True
    for value in ("1", "yes", "on", ""):
        assert load_settings(DEBUG=value).DEBUG_MODE is False


def test_validation_lists_every_missing_key(load_settings):
    ok, errors = load_settings().validate_config()
    assert ok is False
    assert len(errors) == 3
    assert any("ANTHROPIC_API_KEY" in e for e in errors)
    assert any("ELEVENLABS_API_KEY" in e for e in errors)
    assert any("DEDALUS_API_KEY" in e for e in errors)


def test_validation_passes_with_all_keys_and_leaves_no_probe_file(load_settings, tmp_path):
    s = load_settings(ANTHROPIC_API_KEY="a", ELEVENLABS_API_KEY="e", DEDALUS_API_KEY="d")
    assert s.validate_config() == (True, [])
    assert not (tmp_path / "output" / ".write_test").exists()


def test_print_config_never_prints_key_values(load_settings, capsys):
    s = load_settings(ANTHROPIC_API_KEY="sk-secret-value", ELEVENLABS_API_KEY="e", DEDALUS_API_KEY="d")
    s.print_config()
    out = capsys.readouterr().out
    assert "sk-secret-value" not in out and "Anthropic ✅" in out
