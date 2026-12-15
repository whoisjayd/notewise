import base64
import html
import json
import os
import subprocess
import sys

import pytest

from notewise.domain.errors import AppError
from notewise.domain.models import ExportFormat
from notewise.infrastructure.exporters import DocumentExporter
from notewise.infrastructure.exporters import diagram_renderer as drawing
from notewise.infrastructure.exporters import pdf_renderer as pdf
from notewise.infrastructure.exporters.html_renderer import (
    diagram_sources,
    render_body,
    render_document,
)
from notewise.infrastructure.exporters.pdf_renderer import find_browser


GRAPH = "graph TD\n  A --> B\n"
SVG = '<svg viewBox="0 0 120.5 80" xmlns="http://www.w3.org/2000/svg"><g/></svg>'
NOTE = f"# T\n\n```mermaid\n{GRAPH}```\n\n```python\nx = 1\n```\n"


def _fake_dump(monkeypatch, results=None, *, raw=None, returncode=0):
    """Make the browser write the page a real one would after running Mermaid."""

    def run(command, **kwargs):
        text = raw
        if text is None:
            text = f'<pre id="out">{html.escape(json.dumps(results))}</pre>'
        kwargs["stdout"].write(f"<html><body>{text}</body></html>".encode())
        return subprocess.CompletedProcess(command, returncode)

    monkeypatch.setattr(pdf.subprocess, "run", run)


def test_sources_are_the_mermaid_blocks_once():
    markdown = f"```mermaid\n{GRAPH}```\n\n```mermaid\n{GRAPH}```\n\n```text\nA\n```\n"

    assert diagram_sources(markdown) == [GRAPH]
    assert diagram_sources("# Nothing here") == []


def test_a_drawn_diagram_becomes_an_image_of_its_own_size():
    body = render_body(NOTE, diagrams={GRAPH: SVG})

    assert 'width="120" height="80"' in body
    encoded = body.split("base64,")[1].split('"')[0]
    assert base64.b64decode(encoded).decode() == SVG
    assert "A --" not in body
    assert '<pre class="highlight">' in body


def test_an_undrawn_diagram_stays_a_code_block():
    body = render_body(NOTE)

    assert "A --&gt; B" in body
    assert "<img" not in body


def test_svg_is_never_placed_as_markup():
    hostile = '<svg viewBox="0 0 1 1"><script>alert(1)</script></svg>'

    page = render_document(NOTE, "T", {GRAPH: hostile})

    assert "<script" not in page
    assert "img-src data:" in page
    assert "default-src 'none'" in page


def test_text_that_looks_like_a_marker_is_not_replaced():
    body = render_body("diagram-0\n\n" + NOTE, diagrams={GRAPH: SVG})

    assert body.count("<img") == 1
    assert "diagram-0" in body


def test_diagrams_are_drawn_once_each(monkeypatch, tmp_path):
    _fake_dump(monkeypatch, [{"svg": SVG}])

    drawn = drawing.render_diagrams([GRAPH, GRAPH], "browser")

    assert drawn == {GRAPH: SVG}


def test_nothing_runs_without_diagrams(monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("the browser must not start")

    monkeypatch.setattr(pdf.subprocess, "run", boom)

    assert drawing.render_diagrams([], "browser") == {}


def test_a_diagram_that_will_not_draw_is_reported(monkeypatch):
    _fake_dump(monkeypatch, [{"error": "Parse error\n"}, {"nope": 1}])

    result = drawing.render_diagrams([GRAPH, "x"], "browser")

    assert isinstance(result[GRAPH], AppError)
    assert "Parse error" in result[GRAPH].message
    assert isinstance(result["x"], AppError)


def test_a_huge_drawing_is_refused(monkeypatch):
    _fake_dump(monkeypatch, [{"svg": "<svg>" + "x" * 2_000_001}])

    assert "too large" in drawing.render_diagrams([GRAPH], "browser")[GRAPH].message


@pytest.mark.parametrize(
    "raw",
    ["<p>no result</p>", '<pre id="out">{not json</pre>', '<pre id="out">[]</pre>'],
)
def test_unusable_browser_output_is_an_error(monkeypatch, raw):
    _fake_dump(monkeypatch, raw=raw)

    with pytest.raises(AppError):
        drawing.render_diagrams([GRAPH], "browser")


def _export(tmp_path, fmt, browser):
    exporter = DocumentExporter(lambda: browser)
    return exporter.export(NOTE, title="T", stem=tmp_path / "n", fmt=fmt)


def test_html_export_draws_diagrams(tmp_path, monkeypatch):
    _fake_dump(monkeypatch, [{"svg": SVG}])

    result = _export(tmp_path, ExportFormat.HTML, "browser")

    assert result.warnings == ()
    assert "data:image/svg+xml;base64," in result.path.read_text(encoding="utf-8")


def test_export_without_a_browser_keeps_code_and_warns(tmp_path):
    result = _export(tmp_path, ExportFormat.HTML, None)

    assert "Diagrams not drawn" in result.warnings[0]
    assert "A --&gt; B" in result.path.read_text(encoding="utf-8")


def test_a_failing_browser_keeps_code_and_warns(tmp_path, monkeypatch):
    _fake_dump(monkeypatch, returncode=1, raw="")

    result = _export(tmp_path, ExportFormat.HTML, "browser")

    assert "Diagrams not drawn" in result.warnings[0]


def test_one_bad_diagram_warns_with_a_count(tmp_path, monkeypatch):
    note = NOTE + "\n```mermaid\nbad\n```\n"
    _fake_dump(monkeypatch, [{"svg": SVG}, {"error": "bad"}])
    exporter = DocumentExporter(lambda: "browser")

    result = exporter.export(
        note, title="T", stem=tmp_path / "n", fmt=ExportFormat.HTML
    )

    assert "(1 of 2)" in result.warnings[0]


def test_docx_keeps_diagrams_as_code_and_says_so(tmp_path):
    result = _export(tmp_path, ExportFormat.DOCX, None)

    assert result.warnings == ("Diagrams stay as Mermaid code in DOCX.",)
    assert _export(tmp_path, ExportFormat.DOCX, None).path.is_file()


@pytest.mark.skipif(find_browser() is None, reason="needs Edge, Chrome or Chromium")
@pytest.mark.skipif(
    sys.platform == "linux" and bool(os.environ.get("CI")),
    reason="hosted Linux runners block the browser sandbox",
)
def test_a_real_browser_draws_and_rejects_diagrams():
    browser = find_browser()
    assert browser is not None

    drawn = drawing.render_diagrams([GRAPH, "not a diagram((("], browser)

    assert drawn[GRAPH].startswith("<svg")
    assert isinstance(drawn["not a diagram((("], AppError)
