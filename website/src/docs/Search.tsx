import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";

import { parsePage } from "./markdown";
import { DOCS_PAGES, docsPath } from "./nav";

// Fetched when search is first opened, not with the page.
const sources = import.meta.glob<string>("../../content/**/*.mdx", {
  query: "?raw",
  import: "default",
});

interface Section {
  href: string;
  page: string;
  heading: string;
  text: string;
}

/** The same ids rehype-slug gives headings. */
function slugify(title: string) {
  return title
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s_-]/gu, "")
    .replace(/\s/g, "-");
}

async function buildIndex(): Promise<Section[]> {
  const pages = await Promise.all(
    DOCS_PAGES.map(async (slug) => {
      const source = (await sources[`../../content/${slug}.mdx`]?.()) ?? "";
      const { title, description, body } = parsePage(source);
      const sections: Section[] = [
        { href: docsPath(slug), page: title, heading: "", text: description },
      ];
      let fenced = false;
      for (const line of body.split("\n")) {
        if (line.trimStart().startsWith("```")) fenced = !fenced;
        const heading = !fenced && /^#{2,3} (.+?)\s*$/.exec(line);
        if (heading) {
          const name = heading[1]!.replace(/[`*]/g, "");
          sections.push({
            href: `${docsPath(slug)}#${slugify(name)}`,
            page: title,
            heading: name,
            text: "",
          });
        } else if (!/^\s*<\/?[A-Z]/.test(line)) {
          sections[sections.length - 1]!.text += ` ${line.replace(/[`*|]|\]\([^)]*\)|\[/g, "")}`;
        }
      }
      return sections;
    }),
  );
  return pages.flat();
}

function find(index: Section[], query: string) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  return index
    .map((section) => {
      const title = `${section.page} ${section.heading}`.toLowerCase();
      const all = `${title} ${section.text.toLowerCase()}`;
      if (!words.every((word) => all.includes(word))) return null;
      const score = words.filter((word) => title.includes(word)).length;
      const at = Math.max(0, section.text.toLowerCase().indexOf(words[0]!) - 30);
      return { section, score, excerpt: section.text.slice(at, at + 120).trim() };
    })
    .filter((hit) => hit !== null)
    .sort((a, b) => b.score - a.score)
    .slice(0, 8);
}

// The platform never changes while the page is open.
const never = () => () => {};
const isApple = () => /Mac|iPhone|iPad/.test(navigator.userAgent);

export function Search() {
  const apple = useSyncExternalStore(never, isApple, () => false);
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState<Section[]>([]);
  const hits = useMemo(() => find(index, query), [index, query]);

  const open = () => {
    dialog.current?.showModal();
    input.current?.focus();
    if (index.length === 0) void buildIndex().then(setIndex);
  };
  const openRef = useRef(open);

  useEffect(() => {
    openRef.current = open;
  });

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openRef.current();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <>
      <button type="button" className="search-button" onClick={open}>
        <span>Search docs</span>
        <kbd>{apple ? "⌘K" : "Ctrl K"}</kbd>
      </button>
      <dialog
        ref={dialog}
        className="search"
        aria-label="Search the documentation"
        onKeyDown={(event) => {
          if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
          event.preventDefault();
          const items = [input.current!, ...dialog.current!.querySelectorAll<HTMLElement>("li a")];
          const at = items.indexOf(document.activeElement as HTMLElement);
          const next = at + (event.key === "ArrowDown" ? 1 : -1);
          items[(next + items.length) % items.length]!.focus();
        }}
      >
        <div className="search-bar">
          <input
            ref={input}
            type="search"
            name="q"
            autoComplete="off"
            spellCheck={false}
            aria-label="Search the documentation"
            placeholder="Search the docs…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== "Enter") return;
              dialog.current?.querySelector<HTMLElement>("li a")?.click();
            }}
          />
          <button type="button" onClick={() => dialog.current?.close()}>
            Close
          </button>
        </div>
        {!query && <p>Type to search every docs page. Arrow keys move, Enter opens.</p>}
        <p className="sr-only" aria-live="polite">
          {query && index.length > 0 ? `${hits.length} results` : ""}
        </p>
        <ul>
          {hits.map(({ section, excerpt }) => (
            <li key={section.href}>
              <a href={section.href} onClick={() => dialog.current?.close()}>
                <strong>
                  {section.page}
                  {section.heading && `, ${section.heading}`}
                </strong>
                <span>{excerpt}</span>
              </a>
            </li>
          ))}
        </ul>
        {query && index.length > 0 && hits.length === 0 && (
          <p>No page mentions that. Try fewer words.</p>
        )}
      </dialog>
    </>
  );
}
