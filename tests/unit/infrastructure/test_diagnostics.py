import datetime
from dataclasses import replace

import pytest

from notewise.infrastructure import diagnostics
from notewise.infrastructure.client_setup.environment import Environment
from notewise.infrastructure.diagnostics import Level, run_checks
from notewise.infrastructure.self_update import Release
from notewise.infrastructure.settings import load_settings


def checks(tmp_path, **changes):
    settings = load_settings(
        {
            "NOTEWISE_HOME": str(tmp_path / "home"),
            "NOTEWISE_OUTPUT_DIR": str(tmp_path / "out"),
        }
    )
    env = Environment(tmp_path, {}, lambda name: None, False)
    found = run_checks(env, replace(settings, **changes), online=False)
    return {check.name: check for check in found}


def test_healthy_machine_without_clients(tmp_path):
    found = checks(tmp_path)

    assert found["clients"].level is Level.WARN
    assert found["output folder"].level is Level.OK
    assert Level.FAIL not in {check.level for check in found.values()}
    assert not (tmp_path / "out").exists()


def test_problems_are_reported(tmp_path, monkeypatch):
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    (tmp_path / ".codex").mkdir()
    monkeypatch.setattr(diagnostics, "find_browser", lambda: None)
    monkeypatch.setattr(diagnostics, "find_spec", lambda name: None)
    monkeypatch.setattr(diagnostics, "_on_path", lambda *args: False)

    found = checks(tmp_path, output_dir=blocker / "out", cookie_file=tmp_path / "none")

    assert found["output folder"].level is Level.FAIL
    assert found["cookie file"].level is Level.FAIL
    assert found["PDF export"].level is Level.WARN
    assert found["JavaScript runtime"].level is Level.WARN
    assert "run notewise setup" in found["codex server"].detail


@pytest.mark.parametrize(
    ("found", "level"),
    [
        ((3, 51, 3), Level.OK),
        ((3, 50, 7), Level.OK),
        ((3, 50, 4), Level.WARN),
        ((3, 45, 1), Level.WARN),
    ],
)
def test_sqlite_versions(found, level):
    assert diagnostics._sqlite(found).level is level


def test_old_and_unreadable_yt_dlp(monkeypatch):
    monkeypatch.setattr(diagnostics, "version", lambda name: "2026.01.01")
    today = datetime.date(2026, 12, 1)

    assert diagnostics._yt_dlp(today).level is Level.WARN
    monkeypatch.setattr(diagnostics, "version", lambda name: "unknown")
    assert diagnostics._yt_dlp(today).level is Level.FAIL


def test_update_checks(monkeypatch):
    found = (
        Release("notewise", "1.0", "2.0"),
        Release("yt-dlp", "1.0", None),
        Release("other", "1.0", "1.0"),
    )
    monkeypatch.setattr(diagnostics.self_update, "releases", lambda: found)

    checks = diagnostics._updates()

    assert [check.level for check in checks] == [Level.WARN, Level.OK, Level.OK]
