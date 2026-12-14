# ruff: noqa: RUF001 - right-to-left sample text
import time
from html.parser import HTMLParser

import pytest

from notewise.infrastructure.exporters.html_renderer import (
    render_body,
    render_document,
)


class _Elements(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.found = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, dict(attrs)))


def _elements(html):
    return _Elements(html).found


def _tags(html):
    return {tag for tag, _ in _elements(html)}


HOSTILE = [
    "<script>alert(1)</script>",
    "<img\nsrc=x\nonerror=alert(1)>",
    'text <a\nhref="javascript:alert(1)">x</a>',
    "- item\n\n      <script>alert(1)</script>\n\n  <iframe src=//evil></iframe>",
    "![a](javascript:alert(1))",
    "![a](data:image/png;base64,AAAA)",
    "![a](https://evil.example/x.png)",
    "![a](file:///etc/passwd)",
    "[x](javascript:alert(1))",
    "[x](JaVaScRiPt:alert(1))",
    "[x](&#106;avascript:alert(1))",
    "[x](data:text/html;base64,PHNjcmlwdD4=)",
    "[x](vbscript:msgbox)",
    "[x](//evil.example/share)",
    '[x](https://ok.example "\\" onmouseover=\\"alert(1)")',
    '```"><script>alert(1)</script>\ncode\n```',
    "$\\text{<script>alert(1)</script>}$",
    "$\\text{<img src=x onerror=alert(1)>}$",
    "$\\href{javascript:alert(1)}{x}$",
    "<style>@import url(//evil)</style>",
    '| a |\n|:-:|\n| <b onclick="x">b</b> |',
]


@pytest.mark.parametrize("markdown", HOSTILE)
@pytest.mark.parametrize("rich", [True, False])
def test_hostile_markdown_produces_no_active_content(markdown, rich):
    for tag, attrs in _elements(render_body(markdown, rich=rich)):
        assert tag not in {"script", "img", "iframe", "style", "object", "svg"}
        assert not any(name.startswith("on") for name in attrs)
        assert "src" not in attrs
        if href := attrs.get("href"):
            assert href.startswith(("http:", "https:", "mailto:"))


def test_page_has_csp_and_no_remote_resources():
    page = render_document("![pic](https://example.com/a.png)", "T </title><script>")

    assert "default-src 'none'" in page
    assert "<script" not in page
    assert "@import" not in page
    assert "url(" not in page
    assert "prefers-color-scheme: dark" in page
    assert "@media print" in page


def test_images_become_links():
    body = render_body("![diagram](https://example.com/a.png)")

    assert 'href="https://example.com/a.png"' in body
    assert ">diagram</a>" in body


def test_safe_links_survive():
    body = render_body("[a](https://x.test/?t=754s) [m](mailto:a@b.test)")

    assert 'href="https://x.test/?t=754s"' in body
    assert 'href="mailto:a@b.test"' in body


def test_tables_and_alignment_survive():
    body = render_body("| a | b |\n|:-:|--:|\n| 1 | 2 |")

    assert "<table>" in body
    assert "text-align:center" in body


def test_known_language_is_highlighted_and_unknown_is_escaped():
    assert '<span class="k">def</span>' in render_body("```python\ndef f(): ...\n```")
    assert "&lt;b&gt;" in render_body("```nope-lang\n<b>\n```")


@pytest.mark.parametrize(
    "markdown",
    [
        "$x^2$",
        "公式$x^2$です",
        "so $a + b$.",
        "$$x^2$$",
        "$$\nx^2\n$$",
        "Inline $$ a = b $$ here",
        "- item\n\n  $$\n  x^2\n  $$",
        "> $$x^2$$",
    ],
)
def test_math_is_rendered(markdown):
    body = render_body(markdown)

    assert "math" in _tags(body)
    assert "$" not in body


@pytest.mark.parametrize(
    "text",
    [
        "It costs $5 and $10 today",
        "$5-$10",
        "Set $HOME and $PATH first",
        "Use $HOME/$USER here",
        "paid in US$ only, not A$",
        "the $$ variable and $$ again",
        "$$\nnever closed",
        "a lone $ sign",
        r"\$x\$",
    ],
)
def test_ordinary_dollars_are_left_alone(text):
    body = render_body(text)

    assert "math" not in _tags(body)
    assert body.count("$") == text.count("$")


def test_dollars_in_code_are_not_math():
    body = render_body("`$x$`\n\n```\n$$\ny\n$$\n```\n\n    $z$")

    assert "math" not in _tags(body)


def test_unparsable_math_falls_back_to_source():
    assert "$\\frac{$" in render_body("$\\frac{$")


def test_math_stays_as_source_without_rich_output():
    body = render_body("$x^2$", rich=False)

    assert "$x^2$" in body
    assert "math" not in _tags(body)


def test_cjk_and_right_to_left_text_survive():
    markdown = "# 学习笔记 日本語 한글\n\nمرحبا بالعالم\n\nשלום עולם"

    page = render_document(markdown, "笔记")

    for text in ("学习笔记 日本語 한글", "مرحبا بالعالم", "שלום עולם", "笔记"):
        assert text in page
    assert '<p dir="auto">שלום' in page


def test_characters_no_format_can_store_are_removed():
    body = render_body("a\x00b\x0bc\ud800d")

    assert body.encode()
    assert "\x0b" not in body


def test_a_long_dollar_run_renders_quickly():
    started = time.perf_counter()

    html = render_body("$" * 100_000)

    assert html.count("$") == 100_000
    assert time.perf_counter() - started < 2


def test_footnotes_link_both_ways():
    body = render_body("Claim.[^1]\n\n[^1]: Source, <https://example.com/s>")

    assert 'href="#fn1"' in body
    assert 'id="fn1"' in body
    assert 'href="https://example.com/s"' in body


def test_contents_lists_sections_once():
    markdown = "# T\n\n## One (1:05)\n\n### Two\n\n### Check\n\n## Three\n\n### Check\n"

    body = render_body(markdown)

    assert body.index("</h1>") < body.index('class="contents"') < body.index("<h2")
    assert '<a href="#h-1"' in body
    assert ">One</a>" in body
    assert ">Check</a>" not in body


def test_a_heading_timestamp_loses_its_brackets():
    body = render_body("## Trees ([1:05](https://example.com/?t=65s))")

    assert "Trees\u2003<a " in body
    assert ">1:05</a></h2>" in body


def test_short_documents_have_no_contents():
    assert "contents" not in render_body("# T\n\n## One\n\ntext")


def test_comments_are_not_printed():
    body = render_body("text\n\n<!-- notewise:draft -->\n\n```\n<!-- code -->\n```")

    assert "notewise" not in body
    assert "&lt;!-- code --&gt;" in body


@pytest.mark.parametrize("target", ["other.html", "//evil.test", "#top", "file:///x"])
def test_only_web_links_and_own_anchors_survive(target):
    assert "href" not in render_body(f"[x]({target})")


def test_a_repeated_footnote_keeps_its_plain_number():
    body = render_body("a[^1] b[^1]\n\n[^1]: Source.\n")

    assert body.count("[1]") == 2
    assert "[1:1]" not in body


def test_code_blocks_keep_one_background_in_both_themes():
    page = render_document("```python\nx = 1\n```\n", "T")

    # After the syntax themes, so their own backgrounds do not win.
    assert "pre.highlight { background: var(--code); }" in page
    assert "pre code { padding: 0; background: none; }" in page
