from src.config.settings import Settings


def test_paper_mode_defaults_disabled():
    settings = Settings(_env_file=None)
    assert settings.paper_mode is False
    assert settings.dry_run is False


def test_live_mode_is_allowed():
    settings = Settings(_env_file=None, paper_mode=False, dry_run=False)
    assert settings.paper_mode is False
    assert settings.dry_run is False
