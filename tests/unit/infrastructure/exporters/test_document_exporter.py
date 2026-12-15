# ruff: noqa: RUF001 - right-to-left sample text
import subprocess
import urllib.request
from io import BytesIO
from pathlib import Path

import docx
import pytest
from docx import Document

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import ExportFormat
from notewise.infrastructure.exporters import DocumentExporter, document_exporter
from notewise.infrastructure.exporters import pdf_renderer as pdf
from notewise.infrastructure.exporters.docx_renderer import render_docx


def _export(tmp_path, fmt, markdown="# Hi", browser=None):
    exporter = DocumentExporter(lambda: browser)
    return exporter.export(markdown, title="T", stem=tmp_path / "v1.2 intro", fmt=fmt)


def _docx_text(data):
    document = Document(BytesIO(data))
    cells = [c.text for t in document.tables for r in t.rows for c in r.cells]
    return "\n".join([p.text for p in document.paragraphs] + cells)


def test_html_keeps_dots_in_the_stem_and_overwrites(tmp_path):
    _export(tmp_path, ExportFormat.HTML, "old")
    result = _export(tmp_path, ExportFormat.HTML, "new")

    assert result.path == tmp_path / "v1.2 intro.html"
    assert result.warnings == ()
    assert "new" in result.path.read_text(encoding="utf-8")


def test_write_failure_is_reported(tmp_path, monkeypatch):
    def locked(*args, **kwargs):
        raise PermissionError(13, "denied")

    monkeypatch.setattr(document_exporter, "atomic_write", locked)

    with pytest.raises(AppError) as raised:
        _export(tmp_path, ExportFormat.HTML)

    assert raised.value.code is ErrorCode.EXPORT_FAILED


def test_pdf_without_a_browser_saves_html_and_warns(tmp_path):
    result = _export(tmp_path, ExportFormat.PDF)

    assert result.fmt is ExportFormat.HTML
    assert result.path.suffix == ".html"
    assert "print it to PDF" in result.warnings[0]


def _fake_browser(monkeypatch, *, output=b"%PDF-1.7", returncode=0, error=None):
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        if error:
            raise error
        target = next(a for a in command if a.startswith("--print-to-pdf="))
        if output:
            Path(target.split("=", 1)[1]).write_bytes(output)
        return subprocess.CompletedProcess(command, returncode)

    monkeypatch.setattr(pdf.subprocess, "run", run)
    return calls


def test_pdf_runs_the_browser_safely(tmp_path, monkeypatch):
    calls = _fake_browser(monkeypatch)

    result = _export(tmp_path, ExportFormat.PDF, browser="browser")

    assert result.fmt is ExportFormat.PDF
    assert result.path.read_bytes() == b"%PDF-1.7"
    command, kwargs = calls[0]
    assert command[0] == "browser"
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["stdout"] is subprocess.DEVNULL
    assert kwargs["timeout"] > 0
    assert "shell" not in kwargs
    assert any(a.startswith("--user-data-dir=") for a in command)


@pytest.mark.parametrize(
    "failure",
    [
        {"output": b""},
        {"output": b"nonsense"},
        {"returncode": 1},
        {"error": subprocess.TimeoutExpired("browser", 1)},
        {"error": OSError(2, "missing")},
    ],
)
def test_pdf_failure_falls_back_to_html(tmp_path, monkeypatch, failure):
    _fake_browser(monkeypatch, **failure)

    result = _export(tmp_path, ExportFormat.PDF, browser="browser")

    assert result.fmt is ExportFormat.HTML
    assert result.warnings
    assert not (tmp_path / "v1.2 intro.pdf").exists()


def test_browser_override_wins(monkeypatch):
    monkeypatch.setenv(pdf.BROWSER_ENV, "my-browser")
    monkeypatch.setattr(pdf.shutil, "which", lambda name: f"/bin/{name}")

    assert pdf.find_browser() == "/bin/my-browser"


@pytest.mark.parametrize(
    ("platform", "expected"),
    [
        ("win32", "msedge.exe"),
        ("darwin", "Microsoft Edge"),
        ("linux", "microsoft-edge"),
    ],
)
def test_browser_is_found_on_each_platform(monkeypatch, platform, expected):
    monkeypatch.delenv(pdf.BROWSER_ENV, raising=False)
    monkeypatch.setenv("PROGRAMFILES", "programs")
    monkeypatch.setattr(pdf.sys, "platform", platform)
    monkeypatch.setattr(pdf.Path, "is_file", lambda self: platform != "linux")
    monkeypatch.setattr(pdf.shutil, "which", lambda name: f"/usr/bin/{name}")

    assert pdf.find_browser().endswith(expected)


def test_no_browser_anywhere(monkeypatch):
    monkeypatch.delenv(pdf.BROWSER_ENV, raising=False)
    monkeypatch.setattr(pdf.Path, "is_file", lambda self: False)
    monkeypatch.setattr(pdf.shutil, "which", lambda name: None)

    assert pdf.find_browser() is None


def test_docx_keeps_structure_and_unicode(tmp_path):
    markdown = (
        "# 学习笔记\n\nمرحبا بالعالم\n\nשלום עולם\n\n- one\n  - two\n\n"
        "1. **bold** `code`\n\n   ```py\n   if x:\n       y\n   ```\n\n"
        "| h |\n|---|\n| 中文 |\n\n> quoted\n\n$x^2$ costs $5"
    )

    result = _export(tmp_path, ExportFormat.DOCX, markdown)

    text = _docx_text(result.path.read_bytes())
    for expected in (
        "学习笔记",
        "مرحبا بالعالم",
        "שלום עולם",
        "中文",
        "$x^2$",
        "quoted",
    ):
        assert expected in text
    assert "if x:\n    y" in text


def test_docx_marks_right_to_left_paragraphs():
    document = Document(BytesIO(render_docx("שלום\n\nhello", "T")))

    marked = [p.text for p in document.paragraphs if "w:bidi" in p._p.xml]

    assert marked == ["שלום"]


def test_docx_never_fetches_or_embeds_images(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network access")

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    markdown = (
        "![a](https://evil.example/x.png) ![b](file:///etc/passwd) "
        "![c](data:image/png;base64,AAAA)\n\n<img src=https://evil.example/y>"
    )

    document = Document(BytesIO(render_docx(markdown, "T")))

    assert len(document.inline_shapes) == 0


def test_docx_accepts_hostile_titles_and_control_characters():
    data = render_docx("a\x00\x0bb", "x\x00" * 400)

    assert "ab" in _docx_text(data)


def test_docx_conversion_errors_become_app_errors(monkeypatch):
    def broken(self, data):
        raise IndexError

    monkeypatch.setattr(
        "notewise.infrastructure.exporters.docx_renderer._Converter.feed", broken
    )

    with pytest.raises(AppError) as raised:
        render_docx("x", "T")

    assert raised.value.code is ErrorCode.EXPORT_FAILED


def test_docx_numbers_each_list_from_one_and_repeats_no_link(tmp_path):
    markdown = (
        "## A ([1:05](https://example.com/?t=65s))\n\n1. one\n\n## B\n\n1. two[^1]\n\n"
        "## C\n\n[^1]: Source, <https://example.com/s>\n"
    )

    result = DocumentExporter().export(
        markdown, title="T", stem=tmp_path / "T", fmt=ExportFormat.DOCX
    )
    document = docx.Document(str(result.path))
    numbers = [
        p._p.pPr.numPr.numId.val
        for p in document.paragraphs
        if p.style.name == "List Number"
    ]
    text = "\n".join(p.text for p in document.paragraphs)

    assert len(set(numbers)) == 3
    assert text.count("https://example.com/s") == 1
    assert "#h-" not in text
    assert "#fn" not in text
    assert "?t=65s" not in text
    assert round(document.sections[0].page_width.mm) == 210


def test_docx_keeps_the_heading_that_follows_a_table(tmp_path):
    markdown = "| a | b |\n|-|-|\n| 1 | 2 |\n\n## Next\n\ntext\n"

    result = DocumentExporter().export(
        markdown, title="T", stem=tmp_path / "T", fmt=ExportFormat.DOCX
    )
    document = docx.Document(str(result.path))
    paragraphs = [(p.style.name, p.text) for p in document.paragraphs]

    assert paragraphs == [("Heading 2", "Next"), ("Normal", "text")]
    assert document.tables[0].rows[0].cells[0].paragraphs[0].runs[0].bold


def test_docx_shades_code_blocks_only():
    document = Document(BytesIO(render_docx("Uses `x`.\n\n```\nx = 1\n```\n", "T")))

    shaded = [p.text for p in document.paragraphs if p._p.xpath("./w:pPr/w:shd")]

    assert shaded == ["x = 1"]


QUIZ = """# Quiz: T

## Binary trees

**Q1.** What is the *height*?	Tabs go.

A) Always n
B) log n <b>when</b> balanced
C) 1
D) 2

**Answer: B)**
**Explanation:** A balanced tree halves the options.
"""


def test_anki_export_writes_importable_cards(tmp_path):
    result = _export(tmp_path, ExportFormat.ANKI, QUIZ)

    assert result.path.name == "v1.2 intro.anki.txt"
    lines = result.path.read_text(encoding="utf-8").splitlines()
    assert lines[:5] == [
        "#separator:tab",
        "#html:true",
        "#notetype:Basic",
        "#deck:T",
        "#tags column:3",
    ]
    front, back, tag = lines[5].split("\t")
    assert front.startswith("What is the <em>height</em>? Tabs go.<br>A) Always n")
    assert back.startswith("<b>B) log n &lt;b&gt;when")
    assert back.endswith("A balanced tree halves the options.")
    assert tag == "Binary_trees"
    assert len(lines) == 6


def test_anki_export_needs_a_quiz(tmp_path):
    with pytest.raises(AppError) as error:
        _export(tmp_path, ExportFormat.ANKI, "# Notes\n\n## Idea\n\nText.")

    assert error.value.code is ErrorCode.INVALID_INPUT
