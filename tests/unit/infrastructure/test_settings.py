import os
from pathlib import Path

from notewise.infrastructure.settings import load_settings


def test_defaults():
    settings = load_settings({})

    assert settings.home == Path.home() / ".notewise"
    assert settings.output_dir == Path.home() / "NoteWise"
    assert (settings.cookie_file, settings.proxy, settings.language) == (None,) * 3


def test_variables(tmp_path):
    settings = load_settings(
        {
            "NOTEWISE_HOME": str(tmp_path / "home"),
            "NOTEWISE_OUTPUT_DIR": str(tmp_path / "out"),
            "NOTEWISE_COOKIE_FILE": "~/cookies.txt",
            "NOTEWISE_PROXY": "http://proxy:1",
            "NOTEWISE_LANGUAGE": "de",
            "CLAUDE_PROJECT_DIR": str(tmp_path),
        }
    )

    assert settings.home == tmp_path / "home"
    assert settings.output_dir == tmp_path / "out"
    assert settings.cookie_file == Path.home() / "cookies.txt"
    assert settings.proxy == "http://proxy:1"
    assert settings.language == "de"


def test_project_folder(tmp_path):
    env = {"CLAUDE_PROJECT_DIR": str(tmp_path / "claude"), "NOTEWISE_OUTPUT_DIR": ""}

    assert load_settings(env).output_dir == tmp_path / "claude" / "notes"
    assert load_settings(env, tmp_path).output_dir == tmp_path / "notes"


def test_reads_the_process_environment_without_changing_it(monkeypatch, tmp_path):
    monkeypatch.setenv("NOTEWISE_HOME", str(tmp_path))
    before = dict(os.environ)

    assert load_settings().home == tmp_path
    assert dict(os.environ) == before
