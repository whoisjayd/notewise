import json

import pytest
from typer.testing import CliRunner

from notewise.cli.app import _read_markdown, _split_sections, app
from notewise.domain.errors import AppError
from notewise.services.note_service import MAX_MARKDOWN_BYTES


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


def test_oversized_markdown_cut_mid_character_is_still_read(tmp_path):
    path = tmp_path / "big.md"
    path.write_bytes(b"a" * MAX_MARKDOWN_BYTES + "é".encode())

    assert len(_read_markdown(str(path)).encode()) > MAX_MARKDOWN_BYTES - 1


def test_plain_output_and_version():
    assert "job_id: job-" in invoke("job", "open", "aaaaaaaaaaa").stdout
    assert invoke("--version").stdout.startswith("version: ")


def test_split_sections_cuts_at_markers():
    text = "\n<!-- notewise:part 2 -->\nb\n\n<!-- notewise:part 1 -->\na\n"

    assert [(s.part, s.markdown) for s in _split_sections(text)] == [
        (2, "b"),
        (1, "a"),
    ]


def test_split_sections_refuses_text_before_a_marker():
    with pytest.raises(AppError):
        _split_sections("loose\n<!-- notewise:part 1 -->\na")


CHAPTER_BODY = (
    "## Overview\n\n### After this\n\n- x\n\n### Before\n\n- y\n\n"
    "## Idea\n\ntext\n\n### Check yourself\n\n1. Why?\n\n**Answers**\n\n1. So.\n\n"
    "## Summary\n\nsum\n\n## Terms\n\n| a | b |\n|-|-|\n| 1 | 2 |\n"
)


def test_read_and_edit_a_finished_note(tmp_path):
    source = tmp_path / "talk.txt"
    source.write_text("hello world", encoding="utf-8")
    body = tmp_path / "body.md"
    body.write_text(CHAPTER_BODY, encoding="utf-8")
    video_id = data("import", str(source), "--title", "Talk")["video_id"]
    data("save", video_id, "--file", str(body), "--part", "1")
    data("finalize", video_id)
    edits = tmp_path / "edits.json"
    edits.write_text(
        json.dumps([{"op": "replace_text", "old": "sum", "new": "total"}]),
        encoding="utf-8",
    )

    view = data("read", video_id, "--section", "1")
    edited = data("edit", video_id, "--file", str(edits))

    assert view["text"].startswith("## Overview")
    assert edited["edits"] == 1


@pytest.mark.parametrize("content", ["not json", '"text"', '[{"nope": 1}]'])
def test_edit_rejects_a_bad_edits_file(tmp_path, content):
    edits = tmp_path / "edits.json"
    edits.write_text(content, encoding="utf-8")

    result = invoke("edit", "x", "--file", str(edits), "--json")

    assert result.exit_code == 2
