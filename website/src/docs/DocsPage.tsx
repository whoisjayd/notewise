import { useEffect, useState } from "react";

import { Brand } from "@/components/Brand";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { ThemeToggle } from "@/components/ThemeToggle";
import { GITHUB_URL } from "@/lib/siteMeta";
import { useCopyFeedback } from "@/lib/useCopyFeedback";
import { mdxComponents } from "./components";
import type { DocsModule, Heading } from "./content";
import { DOCS_NAV, DOCS_NEXT, DOCS_PAGES, DOCS_TITLES, docsPath } from "./nav";

const title = (slug: string) => DOCS_TITLES[slug] ?? slug;

// One small line icon per group, drawn on a 16px grid.
const GROUP_ICONS: Record<string, string> = {
  Start: "M4 3l9 5-9 5z",
  Use: "M4 2h6l3 3v9H4zM10 2v3h3M6 8.5h5M6 11h5",
  Reference: "M5.5 4.5L2 8l3.5 3.5M10.5 4.5L14 8l-3.5 3.5",
};

function Sidebar({ current }: { current: string }) {
  return (
    <nav aria-label="Documentation">
      {DOCS_NAV.map((section) => (
        <div key={section.group ?? "top"}>
          <p className="label">
            <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
              <path d={GROUP_ICONS[section.group ?? "Start"]} />
            </svg>
            {section.group ?? "Start"}
          </p>
          <ul className="doc-nav">
            {section.pages.map((slug) => (
              <li key={slug}>
                <a href={docsPath(slug)} aria-current={slug === current ? "page" : undefined}>
                  {title(slug)}
                </a>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function Contents({ headings }: { headings: Heading[] }) {
  const [active, setActive] = useState("");
  useEffect(() => {
    const onScroll = () => {
      const passed = headings.filter(
        (heading) =>
          (document.getElementById(heading.id)?.getBoundingClientRect().top ?? 1e9) < 140,
      );
      setActive(passed.at(-1)?.id ?? headings[0]?.id ?? "");
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [headings]);

  if (headings.length === 0) return null;
  return (
    <nav aria-label="Contents" className="contents">
      <p className="label">On this page</p>
      <ul>
        {headings.map((heading) => (
          <li key={heading.id} data-depth={heading.depth}>
            <a href={`#${heading.id}`} aria-current={heading.id === active ? "true" : undefined}>
              {heading.title}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function CopyPage({ slug }: { slug: string }) {
  const { copy, copyState } = useCopyFeedback();
  const [failed, setFailed] = useState(false);
  const markdown = `/docs/${slug}.md`;
  const run = async () => {
    try {
      const response = await fetch(markdown);
      if (!response.ok) throw new Error(String(response.status));
      await copy(await response.text());
      setFailed(false);
    } catch {
      setFailed(true);
    }
  };
  const label = failed
    ? "Copy failed"
    : { idle: "Copy page", copied: "Copied", failed: "Copy failed" }[copyState];
  return (
    <p className="page-actions">
      <button type="button" onClick={() => void run()}>
        {label}
      </button>
      <a href={markdown}>View as Markdown</a>
      <a href={`${GITHUB_URL}/blob/v2/website/content/${slug}.mdx`}>Edit on GitHub</a>
    </p>
  );
}

export function DocsPage({ slug, page }: { slug: string; page: DocsModule }) {
  useEffect(() => {
    const list = document.querySelector(".docs-sidebar");
    const current = list?.querySelector<HTMLElement>('[aria-current="page"]');
    if (list && current && current.offsetTop > list.clientHeight - 40) {
      list.scrollTop = current.offsetTop - list.clientHeight / 2;
    }
  }, [slug]);

  const Content = page.default;
  const at = DOCS_PAGES.indexOf(slug);
  const previous = DOCS_PAGES[at - 1];
  const next = DOCS_PAGES[at + 1];
  const group = DOCS_NAV.find((s) => (s.pages as readonly string[]).includes(slug))?.group;

  return (
    <div className="docs">
      <aside className="docs-rail" aria-label="Sidebar">
        <div className="rail-head">
          <Brand />
          <a className="badge" href="/docs/migrate" title="2.0 is a preview, not on PyPI yet">
            2.0 preview
          </a>
        </div>
        <div className="docs-sidebar">
          <Sidebar current={slug} />
        </div>
        <div className="rail-end">
          <nav aria-label="Site">
            <ul className="rail-links">
              <li>
                <a href="/install">
                  <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                    <path d="M8 2v8M4.5 7L8 10.500 11.5 7M3 13.500h10" />
                  </svg>
                  Install
                </a>
              </li>
              <li>
                <a href="/#output-heading">
                  <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                    <path d="M4 2h6l3 3v9H4zM10 2v3h3M6 8.500h5M6 11h5" />
                  </svg>
                  Sample notes
                </a>
              </li>
            </ul>
          </nav>
          <ThemeToggle />
        </div>
      </aside>

      <div className="column">
        <SiteHeader current="Docs" menu={<Sidebar current={slug} />} />

        <button type="button" className="docs-trail" popoverTarget="site-menu">
          <span>
            {group ?? "Start"} / <strong>{title(slug)}</strong>
          </span>
          <span aria-hidden="true">All pages ▾</span>
        </button>

        <aside className="docs-side" aria-label="On this page">
          <Contents headings={page.toc} />
          <CopyPage slug={slug} />
        </aside>

        <main id="main-content" tabIndex={-1} className="docs-main">
          <article className="doc" key={slug}>
            <nav aria-label="Breadcrumb" className="crumbs">
              <ol>
                <li>
                  <a href="/docs">Docs</a>
                </li>
                {group && <li>{group}</li>}
                <li aria-current="page">{title(slug)}</li>
              </ol>
            </nav>
            <h1>{page.frontmatter.title}</h1>
            <p className="lede">{page.frontmatter.description}</p>
            <CopyPage slug={slug} />
            {page.toc.length > 1 && (
              <details className="inline-contents">
                <summary>On this page</summary>
                <ul>
                  {page.toc.map((heading) => (
                    <li key={heading.id} data-depth={heading.depth}>
                      <a href={`#${heading.id}`}>{heading.title}</a>
                    </li>
                  ))}
                </ul>
              </details>
            )}
            <Content components={mdxComponents} />
          </article>
          <section className="related" aria-labelledby="related">
            <h2 id="related">Related</h2>
            <ul>
              {DOCS_NEXT[slug]?.map(([to, text]) => (
                <li key={to}>
                  <a href={docsPath(to)}>{title(to)}</a>
                  <span>{text}</span>
                </li>
              ))}
            </ul>
          </section>
          <nav className="pager" aria-label="Previous and next pages">
            {previous ? (
              <a href={docsPath(previous)} rel="prev">
                <span>
                  Previous <kbd aria-hidden="true">←</kbd>
                </span>
                {title(previous)}
              </a>
            ) : (
              <span />
            )}
            {next && (
              <a href={docsPath(next)} rel="next">
                <span>
                  <kbd aria-hidden="true">→</kbd> Next
                </span>
                {title(next)}
              </a>
            )}
          </nav>
        </main>
        <SiteFooter />
      </div>
    </div>
  );
}
