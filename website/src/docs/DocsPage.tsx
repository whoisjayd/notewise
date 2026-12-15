import { useEffect, useState } from "react";

import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Brand } from "@/components/Brand";
import { Search } from "./Search";
import { editUrl } from "@/lib/siteMeta";
import { useCopyFeedback } from "@/lib/useCopyFeedback";
import { mdxComponents } from "./components";
import type { DocsModule, Heading } from "./content";
import { DOCS_NAV, DOCS_PAGES, DOCS_TITLES, docsPath, type DocsSlug } from "./nav";

const title = (slug: DocsSlug) => DOCS_TITLES[slug];

/** One section's pages, so the desktop rail never needs a scrollbar. The menu on small screens lists all. */
function Sidebar({ current, only }: { current: string; only?: string }) {
  return (
    <nav aria-label="Documentation">
      {DOCS_NAV.filter((section) => !only || section.group === only).map((section) => (
        <div key={section.group} className="nav-group">
          <p className="label">{section.group}</p>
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

function SectionTabs({ group }: { group: string | undefined }) {
  return (
    <nav aria-label="Sections" className="tabs-bar">
      <ul>
        {DOCS_NAV.map((section) => (
          <li key={section.group}>
            <a
              href={docsPath(section.pages[0])}
              aria-current={section.group === group ? "true" : undefined}
            >
              {section.group}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function Contents({ headings }: { headings: Heading[] }) {
  const [active, setActive] = useState("");
  useEffect(() => {
    const onScroll = () => {
      const passed = headings.filter(
        (heading) =>
          (document.getElementById(heading.id)?.getBoundingClientRect().top ?? 1e9) < 112,
      );
      setActive(passed.at(-1)?.id ?? headings[0]?.id ?? "");
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [headings]);

  if (headings.length === 0) return null;
  return (
    <nav aria-label="On this page" className="contents">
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
  const run = async () => {
    try {
      const response = await fetch(`/docs/${slug}.md`);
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
    <button type="button" className="button small" onClick={() => void run()}>
      <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
        <path d="M5.500 5.500h7v8h-7zM3.500 10.500v-8h7" />
      </svg>
      {label}
    </button>
  );
}

function PageActions({ slug }: { slug: string }) {
  return (
    <div className="page-actions">
      <CopyPage slug={slug} />
      <a href={`/docs/${slug}.md`}>View as Markdown</a>
      <a href={editUrl(slug)}>Edit on GitHub</a>
    </div>
  );
}

export function DocsPage({ slug, page }: { slug: DocsSlug; page: DocsModule }) {
  const Content = page.default;
  const at = DOCS_PAGES.indexOf(slug);
  const previous = DOCS_PAGES[at - 1];
  const next = DOCS_PAGES[at + 1];
  const group = DOCS_NAV.find((s) => (s.pages as readonly string[]).includes(slug))?.group;

  return (
    <div className="shell">
      <aside className="rail" aria-label="Sidebar">
        <div className="rail-head">
          <Brand />
        </div>
        <div className="docs-sidebar rail-scroll">
          <Sidebar current={slug} only={group} />
        </div>
        <div className="rail-end">
          <ThemeToggle />
        </div>
      </aside>

      <div className="column">
        <SiteHeader
          current="Docs"
          search
          start={<SectionTabs group={group} />}
          menu={<Sidebar current={slug} />}
        />
        <div className="docs-body">
          <main id="main-content" tabIndex={-1} className="docs-main">
            <article className="doc" key={slug}>
              <h1>{page.frontmatter.title}</h1>
              <p className="lede">{page.frontmatter.description}</p>
              <PageActions slug={slug} />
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
            <nav className="pager" aria-label="Previous and next pages">
              {previous ? (
                <a href={docsPath(previous)} rel="prev">
                  <span>← Previous</span>
                  {title(previous)}
                </a>
              ) : (
                <span />
              )}
              {next && (
                <a href={docsPath(next)} rel="next">
                  <span>Next →</span>
                  {title(next)}
                </a>
              )}
            </nav>
          </main>
          <aside className="docs-toc" aria-label="Search and contents">
            <Search variant="field" />
            <Contents headings={page.toc} />
          </aside>
        </div>
        <SiteFooter />
      </div>
    </div>
  );
}
