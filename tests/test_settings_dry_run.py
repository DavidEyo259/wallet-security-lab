import pytest

from src.config.settings import Settings

def test_paper_mode_defaults_enabled():
    settings = Settings(_env_file=None)
    assert settings.paper_mode is True
    assert settings.dry_run is True


@pytest.mark.parametrize(
    ("paper_mode", "dry_run"),
    ((False, True), (True, False), (False, False)),
)
def test_live_mode_is_rejected(paper_mode, dry_run):
    with pytest.raises(ValueError, match="Live|DRY_RUN|PAPER_MODE"):
        Settings(
            _env_file=None,
            paper_mode=paper_mode,
            dry_run=dry_run,
        )
