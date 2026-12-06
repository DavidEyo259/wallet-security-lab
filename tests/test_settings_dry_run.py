import pytest

from src.config.settings import Settings

def test_paper_mode_defaults_disabled():
    settings = Settings(_env_file=None)
    assert settings.paper_mode is False


@pytest.mark.parametrize(
    ("paper_mode", "dry_run"),
    ((False, True), (True, False), (False, False)),
)
def test_live_mode_is_accepted(paper_mode, dry_run):
    settings = Settings(
        _env_file=None, live_mode=True,
        paper_mode=paper_mode,
        dry_run=dry_run,
    )
    assert settings.paper_mode is paper_mode
    assert settings.dry_run is dry_run


def test_repository_live_configuration():
    settings = Settings(_env_file=".env")
    assert settings.live_mode is True
    assert settings.dry_run is False
    assert settings.paper_mode is False
