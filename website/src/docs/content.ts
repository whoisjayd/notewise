import type { ComponentType } from "react";

export interface Heading {
  id: string;
  title: string;
  depth: number;
}

export interface DocsModule {
  default: ComponentType<{ components?: Record<string, unknown> }>;
  frontmatter: { title: string; description: string };
  toc: Heading[];
}

// One chunk per page: only the page being read is fetched.
const modules = import.meta.glob<DocsModule>("../../content/**/*.mdx");

const loaded = new Map<string, Promise<DocsModule>>();

/**
 * The same promise for a page every time, marked once it resolves, so that
 * React's `use` reads a loaded page at once and a page change shows no blank.
 */
export function loadDocs(slug: string): Promise<DocsModule> {
  const cached = loaded.get(slug);
  if (cached) return cached;
  const page: Promise<DocsModule> = modules[`../../content/${slug}.mdx`]!().then(
    (value) => {
      Object.assign(page, { status: "fulfilled", value });
      return value;
    },
    (error: unknown) => {
      loaded.delete(slug);
      throw error;
    },
  );
  loaded.set(slug, page);
  return page;
}
