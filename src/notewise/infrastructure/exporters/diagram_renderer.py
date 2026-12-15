"""Draw Mermaid diagrams as SVG with an installed Chromium-based browser.

The bundled ``mermaid.min.js`` runs only inside a throwaway page that the browser
opens without network access. Its output is never put in a page as markup: the
HTML renderer embeds each drawing as an image, where an SVG cannot run scripts.
"""

import html
import json
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path

from notewise.domain.errors import AppError
from notewise.infrastructure.exporters.pdf_renderer import (
    BROWSER_FLAGS,
    failed,
    run_browser,
)


_MERMAID = Path(__file__).parent / "assets" / "mermaid.min.js"
_RESULT = re.compile(r'<pre id="out">(.*?)</pre>', re.DOTALL)
_MAX_SVG_BYTES = 2_000_000
# Labels as SVG text, not HTML, so the drawing needs nothing from the page around it.
_PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><script src="{library}"></script></head>
<body><pre id="out"></pre>
<script type="application/json" id="sources">{sources}</script>
<script>
(async () => {{
  const sources = JSON.parse(document.getElementById("sources").textContent);
  mermaid.initialize({{
    startOnLoad: false, securityLevel: "strict", theme: "neutral",
    flowchart: {{ htmlLabels: false }}, class: {{ htmlLabels: false }},
  }});
  const results = [];
  for (let i = 0; i < sources.length; i++) {{
    try {{
      const {{ svg }} = await mermaid.render("diagram" + i, sources[i]);
      results.push({{ svg }});
    }} catch (error) {{
      results.push({{ error: String((error && error.message) || error).slice(0, 200) }});
    }}
  }}
  document.getElementById("out").textContent = JSON.stringify(results);
}})();
</script></body></html>
"""


def render_diagrams(sources: Sequence[str], browser: str) -> dict[str, str | AppError]:
    """Return each source's SVG, or the ``AppError`` that says why it was not drawn.

    Raises ``AppError`` when the browser itself fails.
    """
    unique = list(dict.fromkeys(sources))
    if not unique:
        return {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        workspace = Path(directory)
        page = workspace / "diagrams.html"
        dump = workspace / "dom.html"
        page.write_text(
            _PAGE.format(
                library=_MERMAID.as_uri(),
                # "<" is escaped so no source can close the script element.
                sources=json.dumps(unique).replace("<", "\\u003c"),
            ),
            encoding="utf-8",
        )
        with dump.open("wb") as output:
            run_browser(
                [
                    browser,
                    *BROWSER_FLAGS,
                    f"--user-data-dir={workspace / 'profile'}",
                    "--virtual-time-budget=30000",
                    "--dump-dom",
                    page.as_uri(),
                ],
                stdout=output,
            )
        found = _RESULT.search(dump.read_text(encoding="utf-8", errors="replace"))
    if not found:
        raise failed("the browser drew no diagrams")
    try:
        results = json.loads(html.unescape(found[1]))
    except ValueError as error:
        raise failed("the browser's diagram output was unreadable") from error
    if not isinstance(results, list) or len(results) != len(unique):
        raise failed("the browser's diagram output was incomplete")
    return {
        source: _drawing(result) for source, result in zip(unique, results, strict=True)
    }


def _drawing(result: object) -> str | AppError:
    svg = result.get("svg") if isinstance(result, dict) else None
    if isinstance(svg, str) and svg.lstrip().startswith("<svg"):
        if len(svg) <= _MAX_SVG_BYTES:
            return svg
        return failed("a diagram is too large")
    reason = result.get("error") if isinstance(result, dict) else None
    return failed(
        f"Mermaid could not draw it: {reason.strip()}" if reason else "not drawn"
    )
