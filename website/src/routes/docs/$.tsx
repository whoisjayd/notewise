import { createFileRoute, notFound, redirect } from "@tanstack/react-router";

import { loadDocs } from "@/docs/content";
import { DocsRoute } from "@/docs/DocsRoute";
import { toMarkdown } from "@/docs/markdown";
import { DOCS_PAGES, docsPath } from "@/docs/nav";
import { redirectFor } from "@/docs/redirects";
import { docsSource } from "@/docs/sources";
import { SITE_URL } from "@/lib/siteMeta";

const slugOf = (splat: string | undefined) => (splat ?? "").replace(/^\/+|\/+$/g, "") || "index";

export const Route = createFileRoute("/docs/$")({
  server: {
    handlers: {
      // `.md` returns the page as Markdown; old addresses move permanently.
      GET: ({ params, next }) => {
        const slug = slugOf(params._splat);
        if (slug.endsWith(".md")) {
          const source = docsSource(slug.slice(0, -3));
          return source === undefined
            ? new Response("Not found\n", { status: 404 })
            : new Response(toMarkdown(source), {
                headers: { "Content-Type": "text/markdown; charset=utf-8" },
              });
        }
        const moved = redirectFor(slug);
        if (moved) return new Response(null, { status: 308, headers: { Location: moved } });
        return next();
      },
    },
  },
  loader: async ({ params }) => {
    const slug = slugOf(params._splat);
    if (slug === "index" && params._splat) throw redirect({ href: "/docs", statusCode: 308 });
    if (!DOCS_PAGES.includes(slug)) throw notFound();
    const { title, description } = (await loadDocs(slug)).frontmatter;
    return { slug, title, description };
  },
  head: ({ loaderData }) => {
    if (!loaderData) return {};
    const title = `${loaderData.title} · NoteWise docs`;
    const url = `${SITE_URL}${docsPath(loaderData.slug)}`;
    return {
      meta: [
        { title },
        { name: "description", content: loaderData.description },
        { property: "og:title", content: title },
        { property: "og:description", content: loaderData.description },
        { property: "og:url", content: url },
      ],
      links: [
        { rel: "canonical", href: url },
        { rel: "alternate", type: "text/markdown", href: `/docs/${loaderData.slug}.md` },
      ],
    };
  },
  component: DocsRoute,
});
