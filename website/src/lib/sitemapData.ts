// The docs sidebar is the source of truth, so the sitemap cannot drift from it.
import { DOCS_PAGES, docsPath } from "@/docs/nav";

export type SitemapEntry = {
  path: string;
  changefreq: "weekly" | "monthly";
  priority: string;
};

export const siteEntries: readonly SitemapEntry[] = [
  { path: "/", changefreq: "weekly", priority: "1.0" },
  { path: "/install", changefreq: "monthly", priority: "0.8" },
];

export const docsEntries: readonly SitemapEntry[] = DOCS_PAGES.map((slug) => ({
  path: docsPath(slug),
  changefreq: "weekly",
  priority: "0.7",
}));
