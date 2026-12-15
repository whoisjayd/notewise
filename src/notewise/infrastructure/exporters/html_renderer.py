"""Turn untrusted Markdown into sanitized, self-contained HTML.

Raw HTML is disabled in the parser and the result is sanitized again with an
allowlist, so neither layer is trusted on its own. The page carries a CSP that
forbids scripts and every remote resource.
"""

import base64
import re
import secrets
from collections import Counter
from collections.abc import Mapping, MutableMapping, Sequence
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
from mdit_py_plugins.footnote import footnote_plugin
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
    "a blockquote br code div em h1 h2 h3 h4 h5 h6 hr li ol p pre s section span strong sup "  # noqa: SIM905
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
    "a": {"href", "title", "id", "class"},
    "code": {"class"},
    "h2": {"id"},
    "h3": {"id"},
    "hr": {"class"},
    "li": {"id", "class"},
    "section": {"class"},
    "sup": {"class"},
    "div": {"class"},
    "ol": {"start"},
    "pre": {"class"},
    "span": {"class"},
    "td": {"style"},
    "th": {"style"},
    **{tag: set(_MATHML_ATTRIBUTES) for tag in _MATHML_TAGS},
}
_URL_SCHEMES = {"http", "https", "mailto"}
_URL_PREFIXES = ("http:", "https:", "mailto:")
# Ids this module or the footnote plugin generates; nothing else may link or anchor.
_ANCHOR = re.compile(r"(?:fnref|fn|h)-?[0-9]+(?::[0-9]+)?")
_VIEW_BOX = re.compile(r'viewBox="-?[\d.]+ -?[\d.]+ (\d+)(?:\.\d+)? (\d+)(?:\.\d+)?"')
_COMMENTS = re.compile(r"(?:\s*<!--(?:(?!-->).)*-->)+\s*", re.DOTALL)
# "Binary search (12:34)" reads as "Binary search" in the contents.
_TIMESTAMP = re.compile(r"\s*\(\d{1,2}(?::\d{2}){1,2}\)\s*$")
_MIN_CONTENTS = 3

_CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
    "base-uri 'none'; form-action 'none'"
)
_CSS = """
:root { color-scheme: light dark; --fg: #1f2328; --bg: #fff; --muted: #59636e;
  --line: #d1d9e0; --code: #f6f8fa; --link: #0a57b0; }
body { margin: 0 auto; padding: 3rem 1.25rem; max-width: 42rem; color: var(--fg);
  background: var(--bg); line-height: 1.6; overflow-wrap: break-word;
  font-family: Charter, "Bitstream Charter", Cambria, Georgia, "Noto Serif", serif; }
h1, h2, h3, h4, h5, h6 { line-height: 1.25; margin: 1.8em 0 .6em;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif; }
h1 { font-size: 2em; margin-top: 0; padding-bottom: .4em;
  border-bottom: 2px solid var(--fg); }
h2 { font-size: 1.45em; border-bottom: 1px solid var(--line); padding-bottom: .25em; }
h3 { font-size: 1.15em; }
p { margin: .7em 0; }
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
h2 a, h3 a { font-weight: 400; font-size: .75em; color: var(--muted); }
ul, ol { padding-inline: 1.6em; }
li { margin: .25em 0; }
blockquote { margin: 1.2em 0; padding: .1em 1em; background: var(--code);
  border-inline-start: .25em solid var(--line); }
code, pre { font-family: ui-monospace, "Cascadia Code", Consolas, monospace;
  background: var(--code); border-radius: 4px; }
code { padding: .1em .3em; font-size: .88em; }
pre { padding: .8em 1em; overflow-x: auto; direction: ltr; text-align: left;
  line-height: 1.4; }
pre code { padding: 0; background: none; }
.diagram { margin: 1.2em 0; padding: .75em; background: #fff; border-radius: 4px;
  text-align: center; overflow-x: auto; }
.diagram img { max-width: 100%; height: auto; }
/* Outranks the background each syntax theme sets, which hides the block. */
pre.highlight { background: var(--code); }
table { border-collapse: collapse; display: block; overflow-x: auto; margin: 1.2em 0; }
th, td { border: 1px solid var(--line); padding: .35em .7em; vertical-align: top; }
th { background: var(--code); text-align: start; }
.contents { margin: 1.5em 0 2.5em; font-size: .95em; }
.contents ul { list-style: none; padding: 0; margin: 0; }
.contents .sub { padding-inline-start: 1.5em; }
.contents li { margin: .1em 0; }
sup { font-size: .72em; line-height: 0; }
.footnotes { font-size: .85em; color: var(--muted); }
.footnotes p { margin: .2em 0; }
.footnote-backref { display: none; }
math { font-family: "Cambria Math", "STIX Two Math", "Latin Modern Math", math; }
.math { overflow-x: auto; text-align: center; margin: 1em 0; }
@page { size: A4; margin: 20mm 20mm 22mm;
  @bottom-center { content: counter(page); font: 9pt system-ui, sans-serif;
    color: #59636e; } }
@media print {
  body { max-width: none; padding: 0; font-size: 10.5pt; line-height: 1.5; }
  pre { white-space: pre-wrap; font-size: 9pt; }
  .math { overflow: visible; }
  table { display: table; width: 100%; font-size: 9.5pt; }
  thead { display: table-header-group; }
  h1, h2, h3, h4 { break-after: avoid; break-inside: avoid; }
  p, li { orphans: 3; widows: 3; }
  pre, table, tr, blockquote, .math { break-inside: avoid; }
  p:has(> strong:only-child) { break-after: avoid; }
}
"""
_DARK_CSS = """
:root { --fg: #e6edf3; --bg: #0d1117; --muted: #9198a1; --line: #3d444d;
  --code: #161b22; --link: #4493f8; }
"""


def diagram_sources(markdown: str) -> list[str]:
    """Return the ``mermaid`` code blocks of ``markdown``, each once, in order."""
    tokens = _build_parser(rich=False).parse(_UNPRINTABLE.sub("", markdown), {})
    found = (token.content for token in tokens if _is_diagram(token))
    return list(dict.fromkeys(found))


def render_body(
    markdown: str,
    *,
    rich: bool = True,
    diagrams: Mapping[str, str] | None = None,
) -> str:
    """Return a sanitized HTML fragment, with contents when there are sections.

    With ``rich`` off, math stays as TeX source and code is not highlighted, which
    suits formats that cannot show MathML or CSS classes. ``diagrams`` maps a
    ``mermaid`` block's source to its drawn SVG; blocks without one stay code.
    """
    parser = _build_parser(rich=rich)
    # A marker nothing in the document can predict stands in for each drawing,
    # so the SVG is added only after sanitizing and never as markup.
    env: dict[str, Any] = {
        "diagrams": diagrams or {},
        "marker": f"diagram-{secrets.token_hex(8)}-",
        "drawn": [],
    }
    tokens = parser.parse(_UNPRINTABLE.sub("", markdown), env)
    contents = _contents(tokens)
    body = nh3.clean(
        parser.renderer.render(tokens, parser.options, env),
        tags=set(_TAGS),
        attributes=_ATTRIBUTES,
        attribute_filter=_filter_attribute,
        url_schemes=_URL_SCHEMES,
        url_relative="pass_through",
        filter_style_properties={"text-align"},
    )
    for number, svg in enumerate(env["drawn"]):
        body = body.replace(f"{env['marker']}{number}", _diagram_image(svg))
    if not contents:
        return body
    head, title_end, rest = body.partition("</h1>\n")
    return head + title_end + contents + rest if title_end else contents + body


def _filter_attribute(_tag: str, attribute: str, value: str) -> str | None:
    """Keep absolute web links and the document's own anchors, nothing relative."""
    if attribute == "href":
        if value.startswith("#"):
            return value if _ANCHOR.fullmatch(value[1:]) else None
        return value if value.lower().startswith(_URL_PREFIXES) else None
    if attribute == "id":
        return value if _ANCHOR.fullmatch(value) else None
    return value


def _unbracket_timestamp(children: list[Token]) -> None:
    """Turn a heading's "Title ([1:05](url))" into the title and a small link."""
    if len(children) < len(("text", "open", "time", "close", "text")):
        return
    before, opening, label, closing, after = children[-5:]
    if (
        before.content.endswith("(")
        and after.content == ")"
        and (opening.type, closing.type) == ("link_open", "link_close")
        and _TIMESTAMP.fullmatch(f"({label.content})")
    ):
        before.content = before.content[:-1].rstrip() + "\u2003"
        after.content = ""


def _contents(tokens: Sequence[Token]) -> str:
    """Give section headings ids and return a list linking to them.

    Headings that repeat (a self-test under each section) are left out.
    """
    found: list[tuple[str, str, str]] = []
    for index, token in enumerate(tokens):
        if token.type != "heading_open" or token.tag not in {"h2", "h3"}:
            continue
        children = tokens[index + 1].children or []
        _unbracket_timestamp(children)
        text = "".join(
            child.content
            for child in children
            if child.type in {"text", "code_inline", "math_inline"}
        )
        anchor = f"h-{len(found) + 1}"
        token.attrSet("id", anchor)
        found.append((token.tag, _TIMESTAMP.sub("", text).strip(), anchor))
    counts = Counter(text for _, text, _ in found)
    entries = [entry for entry in found if entry[1] and counts[entry[1]] == 1]
    if len(entries) < _MIN_CONTENTS:
        return ""
    items = "".join(
        f'<li class="{"sub" if tag == "h3" else "top"}" dir="auto">'
        f'<a href="#{anchor}">{escape(text)}</a></li>\n'
        for tag, text, anchor in entries
    )
    return f'<div class="contents">\n<ul>\n{items}</ul>\n</div>\n'


def render_document(
    markdown: str, title: str, diagrams: Mapping[str, str] | None = None
) -> str:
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
        f"{render_body(markdown, diagrams=diagrams)}"
        "</main>\n</body>\n</html>\n"
    )


def _build_parser(*, rich: bool) -> MarkdownIt:
    parser = MarkdownIt("commonmark", {"html": False})
    parser.enable(["table", "strikethrough"])
    parser.use(footnote_plugin)
    parser.add_render_rule("footnote_caption", _render_footnote_number)
    parser.core.ruler.push("drop_comments", _drop_comments)
    parser.add_render_rule("image", _render_image_as_link)
    parser.add_render_rule("fence", _render_fence)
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


def _render_footnote_number(
    _renderer: RendererHTML,
    tokens: Sequence[Token],
    index: int,
    _options: OptionsDict,
    _env: MutableMapping[str, Any],
) -> str:
    """Print a repeated reference as "[2]", not as the plugin's "[2:1]"."""
    return f"[{tokens[index].meta['id'] + 1}]"


def _drop_comments(state: StateCore) -> None:
    """Hide HTML comments, which would otherwise print as text."""
    kept: list[Token] = []
    for index, token in enumerate(state.tokens):
        if token.type == "inline" and _COMMENTS.fullmatch(token.content):
            kept.pop()  # its paragraph_open; the close is skipped below
            continue
        previous = state.tokens[index - 1] if index else None
        if (
            token.type == "paragraph_close"
            and previous is not None
            and previous.type == "inline"
            and _COMMENTS.fullmatch(previous.content)
        ):
            continue
        kept.append(token)
    state.tokens = kept


def _set_auto_direction(state: StateCore) -> None:
    for token in state.tokens:
        if token.type in _DIRECTIONAL:
            token.attrSet("dir", "auto")


def _is_diagram(token: Token) -> bool:
    return token.type == "fence" and token.info.split()[:1] == ["mermaid"]


def _render_fence(
    renderer: RendererHTML,
    tokens: Sequence[Token],
    index: int,
    options: OptionsDict,
    env: MutableMapping[str, Any],
) -> str:
    """Render a drawn diagram as a placeholder, any other block as usual."""
    token = tokens[index]
    svg = env.get("diagrams", {}).get(token.content) if _is_diagram(token) else None
    if not svg:
        return renderer.fence(tokens, index, options, env)
    env["drawn"].append(svg)
    return f'<div class="diagram">{env["marker"]}{len(env["drawn"]) - 1}</div>\n'


def _diagram_image(svg: str) -> str:
    """An image whose SVG cannot run scripts or load anything, at its own size."""
    data = base64.b64encode(svg.encode()).decode()
    size = _VIEW_BOX.search(svg)
    dimensions = f' width="{size[1]}" height="{size[2]}"' if size else ""
    return f'<img alt="Diagram"{dimensions} src="data:image/svg+xml;base64,{data}">'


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
    run = _dollar_run(state.src, start, state.posMax)
    if run > len("$$"):
        # No delimiter is this long, and retrying inside the run is quadratic.
        if not silent:
            state.pending += "$" * run
        state.pos += run
        return True
    marker = "$" * run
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


def _dollar_run(source: str, start: int, limit: int) -> int:
    end = start
    while end < limit and source[end] == "$":
        end += 1
    return end - start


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
