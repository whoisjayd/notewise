"""Turn untrusted Markdown into sanitized, self-contained HTML.

Raw HTML is disabled in the parser and the result is sanitized again with an
allowlist, so neither layer is trusted on its own. The page carries a CSP that
forbids scripts and every remote resource.
"""

import re
from collections.abc import MutableMapping, Sequence
from html import escape
from typing import Any

import nh3
from latex2mathml.converter import convert as latex_to_mathml
from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markdown_it.rules_block import StateBlock
from markdown_it.rules_core import StateCore
from markdown_it.rules_inline import StateInline
from markdown_it.token import Token
from markdown_it.utils import OptionsDict
from pygments import highlight
from pygments.formatters.html import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound


_MAX_TEX_LENGTH = 5000
_DOLLARS = re.compile(r"\\.|\$+", re.DOTALL)
_ONE_LINE_BLOCK = re.compile(r"\$\$((?:(?!\$\$).)+)\$\$")
# Padded "$$ ... $$" in prose is only math if it looks like it.
_TEX_HINT = re.compile(r"[\\^_=+<>{}]")
# Characters that neither XML (DOCX) nor UTF-8 can carry.
_UNPRINTABLE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_DIRECTIONAL = frozenset(
    {"paragraph_open", "heading_open", "list_item_open", "th_open", "td_open"}
)

_MATHML_TAGS = frozenset(
    "math mrow mi mn mo mtext mspace ms msup msub msubsup mfrac msqrt mroot mover "  # noqa: SIM905
    "munder munderover mmultiscripts mprescripts none mtable mtr mtd mstyle mpadded "
    "mphantom menclose merror".split()
)
_TAGS = _MATHML_TAGS | frozenset(
    "a blockquote br code div em h1 h2 h3 h4 h5 h6 hr li ol p pre s span strong "  # noqa: SIM905
    "table tbody td th thead tr ul".split()
)
_MATHML_ATTRIBUTES = frozenset(
    "accent columnalign columnlines columnspacing depth display displaystyle fence "  # noqa: SIM905
    "form height largeop linethickness lspace mathsize mathvariant maxsize minsize "
    "movablelimits notation rowalign rowlines rowspacing rspace scriptlevel "
    "separator stretchy symmetric voffset width".split()
)
_ATTRIBUTES: dict[str, set[str]] = {
    "*": {"dir"},
    "a": {"href", "title"},
    "code": {"class"},
    "div": {"class"},
    "ol": {"start"},
    "pre": {"class"},
    "span": {"class"},
    "td": {"style"},
    "th": {"style"},
    **{tag: set(_MATHML_ATTRIBUTES) for tag in _MATHML_TAGS},
}
_URL_SCHEMES = {"http", "https", "mailto"}

_CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
)
_CSS = """
:root { color-scheme: light dark; --fg: #1f2328; --bg: #fff; --muted: #59636e;
  --line: #d1d9e0; --code: #f6f8fa; --link: #0969da; }
body { margin: 0 auto; padding: 2rem 1rem; max-width: 46rem; color: var(--fg);
  background: var(--bg); line-height: 1.6; overflow-wrap: break-word;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif; }
h1, h2, h3, h4, h5, h6 { line-height: 1.25; margin: 1.6em 0 .6em; }
a { color: var(--link); }
ul, ol { padding-inline: 2em; }
blockquote { margin-inline: 0; padding-inline-start: 1em; color: var(--muted);
  border-inline-start: .25em solid var(--line); }
code, pre { font-family: ui-monospace, "Cascadia Code", Consolas, monospace;
  background: var(--code); border-radius: 4px; }
code { padding: .1em .3em; font-size: .9em; }
pre { padding: .8em 1em; overflow-x: auto; direction: ltr; text-align: left; }
pre code { padding: 0; }
table { border-collapse: collapse; display: block; overflow-x: auto; }
th, td { border: 1px solid var(--line); padding: .35em .7em; }
math { font-family: "Cambria Math", "STIX Two Math", "Latin Modern Math", math; }
.math { overflow-x: auto; text-align: center; margin: 1em 0; }
@page { margin: 18mm 16mm; }
@media print {
  body { max-width: none; padding: 0; font-size: 11pt; }
  pre { white-space: pre-wrap; }
  .math { overflow: visible; }
  table { display: table; }
  h1, h2, h3, h4 { break-after: avoid; }
  pre, tr, blockquote, .math { break-inside: avoid; }
}
"""
_DARK_CSS = """
:root { --fg: #e6edf3; --bg: #0d1117; --muted: #9198a1; --line: #3d444d;
  --code: #161b22; --link: #4493f8; }
"""


def render_body(markdown: str, *, rich: bool = True) -> str:
    """Return a sanitized HTML fragment.

    With ``rich`` off, math stays as TeX source and code is not highlighted, which
    suits formats that cannot show MathML or CSS classes.
    """
    rendered = _build_parser(rich=rich).render(_UNPRINTABLE.sub("", markdown))
    return nh3.clean(
        rendered,
        tags=set(_TAGS),
        attributes=_ATTRIBUTES,
        url_schemes=_URL_SCHEMES,
        url_relative="deny",
        filter_style_properties={"text-align"},
    )


def render_document(markdown: str, title: str) -> str:
    """Return a complete HTML page that needs no other file or network access."""
    light = HtmlFormatter(style="default").get_style_defs(".highlight")
    dark = HtmlFormatter(style="github-dark").get_style_defs(".highlight")
    styles = (
        f"{_CSS}{light}\n"
        f"@media screen and (prefers-color-scheme: dark) {{{_DARK_CSS}{dark}\n}}"
    )
    return (
        "<!DOCTYPE html>\n"
        "<html>\n<head>\n"
        '<meta charset="utf-8">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{_CSP}">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title dir="auto">{escape(_UNPRINTABLE.sub("", title))}</title>\n'
        f"<style>{styles}</style>\n"
        "</head>\n<body>\n<main>\n"
        f"{render_body(markdown)}"
        "</main>\n</body>\n</html>\n"
    )


def _build_parser(*, rich: bool) -> MarkdownIt:
    parser = MarkdownIt("commonmark", {"html": False})
    parser.enable(["table", "strikethrough"])
    parser.add_render_rule("image", _render_image_as_link)
    parser.core.ruler.push("auto_direction", _set_auto_direction)
    if rich:
        parser.options["highlight"] = _highlight_code
        parser.inline.ruler.before("escape", "math_inline", _math_inline_rule)
        parser.block.ruler.before(
            "fence",
            "math_block",
            _math_block_rule,
            {"alt": ["paragraph", "blockquote", "list"]},
        )
        parser.add_render_rule("math_inline", _render_math)
        parser.add_render_rule("math_block", _render_math)
    return parser


def _set_auto_direction(state: StateCore) -> None:
    for token in state.tokens:
        if token.type in _DIRECTIONAL:
            token.attrSet("dir", "auto")


def _render_image_as_link(
    _renderer: RendererHTML,
    tokens: Sequence[Token],
    index: int,
    _options: OptionsDict,
    _env: MutableMapping[str, Any],
) -> str:
    """Never embed images: they would be fetched when the file is opened."""
    token = tokens[index]
    source = escape(str(token.attrGet("src") or ""))
    return f'<a href="{source}">{escape(token.content or "image")}</a>'


def _highlight_code(code: str, language: str, _attributes: str) -> str:
    """Return highlighted markup, or "" to let the parser escape the code."""
    if not language:
        return ""
    try:
        lexer = get_lexer_by_name(language, stripnl=False)
    except ClassNotFound:
        return ""
    spans = highlight(code, lexer, HtmlFormatter(nowrap=True))
    return f'<pre class="highlight"><code>{spans}</code></pre>\n'


def _math_inline_rule(state: StateInline, silent: bool) -> bool:
    start = state.pos
    if state.src[start] != "$":
        return False
    marker = "$$" if state.src.startswith("$$", start) else "$"
    end = _closing_dollars(state.src, start + len(marker), state.posMax, marker)
    if end < 0 or not _is_math(state.src, start, end, marker):
        if marker == "$":
            return False
        # Consume both, so the second "$" cannot open inline math on its own.
        if not silent:
            state.pending += marker
        state.pos += len(marker)
        return True
    if not silent:
        token = state.push("math_inline", "math", 0)
        token.content = state.src[start + len(marker) : end]
        token.markup = marker
    state.pos = end + len(marker)
    return True


def _closing_dollars(source: str, start: int, limit: int, marker: str) -> int:
    for match in _DOLLARS.finditer(source, start, limit):
        if match[0].startswith("$"):
            return match.start() if match[0] == marker else -1
    return -1


def _is_math(source: str, start: int, end: int, marker: str) -> bool:
    """Reject prices, shell variables and other dollar signs in prose."""
    content = source[start + len(marker) : end]
    before = source[start - 1 : start]
    after = source[end + len(marker) : end + len(marker) + 1]
    if not content.strip() or "`" in content or len(content) > _MAX_TEX_LENGTH:
        return False
    if _is_ascii_alnum(before) or _is_ascii_alnum(after):
        return False
    if content == content.strip():
        return True
    return marker == "$$" and _TEX_HINT.search(content) is not None


def _is_ascii_alnum(character: str) -> bool:
    return character.isascii() and character.isalnum()


def _math_block_rule(
    state: StateBlock, start_line: int, end_line: int, silent: bool
) -> bool:
    if state.is_code_block(start_line):
        return False
    found = _find_math_block(state, start_line, end_line)
    if found is None:
        return False
    if not silent:
        content, last_line = found
        token = state.push("math_block", "math", 0)
        token.content = content
        token.markup = "$$"
        token.map = [start_line, last_line + 1]
        state.line = last_line + 1
    return True


def _find_math_block(
    state: StateBlock, start_line: int, end_line: int
) -> tuple[str, int] | None:
    """Return the TeX and last line of a ``$$`` block, on one line or fenced."""
    first = _line_text(state, start_line)
    if first != "$$":
        one_line = _ONE_LINE_BLOCK.fullmatch(first)
        return (one_line[1], start_line) if one_line else None
    lines: list[str] = []
    for number in range(start_line + 1, end_line):
        line = _line_text(state, number)
        if not line or state.sCount[number] < state.blkIndent:
            break
        if line == "$$":
            return ("\n".join(lines), number) if lines else None
        lines.append(line)
    return None


def _line_text(state: StateBlock, number: int) -> str:
    begin = state.bMarks[number] + state.tShift[number]
    return state.src[begin : state.eMarks[number]].rstrip()


def _render_math(
    _renderer: RendererHTML,
    tokens: Sequence[Token],
    index: int,
    _options: OptionsDict,
    _env: MutableMapping[str, Any],
) -> str:
    token = tokens[index]
    display = "block" if token.markup == "$$" else "inline"
    try:
        math = latex_to_mathml(token.content[:_MAX_TEX_LENGTH], display=display)
    except Exception:  # noqa: BLE001 - the converter raises many unrelated types
        math = escape(f"{token.markup}{token.content}{token.markup}")
    if token.type == "math_block":
        return f'<div class="math">{math}</div>\n'
    return math
