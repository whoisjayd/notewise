/** The sidebar, in order. A slug is a file under website/content/. */
export const DOCS_NAV = [
  { group: "Start", pages: ["index", "learn/first-notes"] },
  {
    group: "Guides",
    pages: [
      "agents",
      "use/notes",
      "use/long-videos",
      "use/edit-notes",
      "use/playlists",
      "use/transcripts",
      "use/quizzes",
      "use/export",
    ],
  },
  {
    group: "Concepts",
    pages: ["explain/how-it-works", "explain/parts", "explain/drafts"],
  },
  {
    group: "Reference",
    pages: [
      "reference/cli",
      "reference/mcp-tools",
      "reference/configuration",
      "reference/clients",
      "reference/files",
      "reference/errors",
      "reference/privacy",
      "reference/contributing",
    ],
  },
  { group: "Help", pages: ["troubleshooting", "migrate"] },
] as const;

/** Every page's slug, so a missing or misspelled one fails the type check. */
export type DocsSlug = (typeof DOCS_NAV)[number]["pages"][number];

export const DOCS_PAGES: readonly DocsSlug[] = DOCS_NAV.flatMap((section) => [...section.pages]);

export function isDocsSlug(slug: string): slug is DocsSlug {
  return (DOCS_PAGES as readonly string[]).includes(slug);
}

export function docsPath(slug: string) {
  return slug === "index" ? "/docs" : `/docs/${slug}`;
}

/** Each page's frontmatter title, so the sidebar does not load every page. */
export const DOCS_TITLES: Record<DocsSlug, string> = {
  index: "Introduction",
  "learn/first-notes": "Tutorial: your first notes",
  agents: "Connect your agent",
  "use/notes": "Write notes from a video",
  "use/long-videos": "Write notes for a long video",
  "use/edit-notes": "Check and correct notes",
  "use/playlists": "Work through a playlist",
  "use/transcripts": "Use your own transcript",
  "use/quizzes": "Make a quiz",
  "use/export": "Export to HTML, PDF and DOCX",
  "explain/how-it-works": "How NoteWise works",
  "explain/parts": "Parts and long videos",
  "explain/drafts": "Coverage, drafts and edits",
  "reference/cli": "CLI",
  "reference/mcp-tools": "MCP tools",
  "reference/configuration": "Configuration",
  "reference/clients": "Supported agents",
  "reference/files": "Files and storage",
  "reference/errors": "Error codes",
  "reference/privacy": "Privacy and security",
  "reference/contributing": "Contributing",
  troubleshooting: "Troubleshooting",
  migrate: "Migrate from 1.x",
};
