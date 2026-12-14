import json

import pytest
from typer.testing import CliRunner

from notewise.cli.app import app


@pytest.fixture(autouse=True)
def environment(tmp_path, monkeypatch):
    monkeypatch.setenv("NOTEWISE_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("NOTEWISE_OUTPUT_DIR", str(tmp_path / "notes"))


def invoke(*args, input=None):
    return CliRunner().invoke(app, list(args), input=input)


def data(*args, **kwargs):
    result = invoke(*args, "--json", **kwargs)
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def test_import_save_finalize_export(tmp_path):
    source = tmp_path / "talk.txt"
    source.write_text("hello world", encoding="utf-8")
    note = tmp_path / "note.md"
    note.write_text("body ✓", encoding="utf-8-sig")

    video_id = data("import", str(source), "--title", "Talk")["video_id"]
    assert data("transcript", video_id)["text"].endswith("hello world")
    assert data("save", video_id, "--file", str(note), "--part", "1")["part"] == 1
    assert data("finalize", video_id)["missing_parts"] == []
    assert data("export", video_id, "--format", "html")["exports"][0]["fmt"] == "html"
    quiz = data("save", video_id, "--file", "-", "--kind", "quiz", input="Q1")
    assert quiz["kind"] == "quiz"


def test_jobs():
    job = data("job", "open", "aaaaaaaaaaa", "bbbbbbbbbbb")

    failed = data(
        "job", "fail", job["job_id"], "aaaaaaaaaaa", "--reason", "no_captions"
    )

    assert failed["schema_version"] == 1
    assert data("job", "status", job["job_id"])["failed"] == 1


def test_error_envelope_and_exit_code():
    result = invoke("job", "status", "job-none", "--json")

    assert result.exit_code == 3
    assert json.loads(result.stdout)["error"]["code"] == "not_found"


def test_error_without_json_goes_to_stderr():
    result = invoke("job", "status", "job-none")

    assert result.exit_code == 3
    assert result.stdout == ""
    assert "Error (not_found)" in result.stderr


def test_unreadable_markdown(tmp_path):
    result = invoke("save", "x", "--file", str(tmp_path / "absent.md"), "--json")

    assert result.exit_code == 2


def test_plain_output_and_version():
    assert "job_id: job-" in invoke("job", "open", "aaaaaaaaaaa").stdout
    assert invoke("--version").stdout.startswith("version: ")
