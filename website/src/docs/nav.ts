/** The sidebar, in order. A slug is a file under website/content/. */
export const DOCS_NAV = [
  { group: null, pages: ["index", "agents", "migrate", "troubleshooting"] },
  {
    group: "Use",
    pages: ["use/notes", "use/playlists", "use/transcripts", "use/quizzes", "use/export"],
  },
  {
    group: "Reference",
    pages: [
      "reference/cli",
      "reference/mcp-tools",
      "reference/configuration",
      "reference/files",
      "reference/errors",
      "reference/privacy",
      "reference/contributing",
    ],
  },
] as const;

export const DOCS_PAGES: readonly string[] = DOCS_NAV.flatMap((section) => [...section.pages]);

export function docsPath(slug: string) {
  return slug === "index" ? "/docs" : `/docs/${slug}`;
}

/** Each page's frontmatter title, so the sidebar does not load every page. */
export const DOCS_TITLES: Record<string, string> = {
  index: "Introduction",
  agents: "Agents",
  migrate: "Migrate from 1.x",
  troubleshooting: "Troubleshooting",
  "use/notes": "Notes",
  "use/playlists": "Playlists",
  "use/transcripts": "Transcripts",
  "use/quizzes": "Quizzes",
  "use/export": "Export",
  "reference/cli": "CLI reference",
  "reference/mcp-tools": "MCP tools",
  "reference/configuration": "Configuration",
  "reference/files": "Files and storage",
  "reference/errors": "Error codes",
  "reference/privacy": "Privacy",
  "reference/contributing": "Contributing",
};

/** Where a reader usually goes after each page. */
export const DOCS_NEXT: Record<string, readonly (readonly [string, string])[]> = {
  index: [
    ["agents", "Choose agents, preview changes or configure one by hand."],
    ["use/notes", "What your agent writes and what NoteWise checks."],
  ],
  agents: [
    ["use/notes", "Make your first set of notes."],
    ["reference/configuration", "Set the output folder, cookie file or proxy."],
  ],
  migrate: [
    ["index", "Install the 2.0 preview."],
    ["agents", "Connect the agent you already use."],
  ],
  troubleshooting: [
    ["reference/errors", "What each error code means."],
    ["agents", "Check or redo the agent setup."],
  ],
  "use/notes": [
    ["use/export", "Turn the notes into HTML, PDF or DOCX."],
    ["use/playlists", "Work through several videos."],
  ],
  "use/playlists": [
    ["use/notes", "How each video is written."],
    ["reference/mcp-tools", "The job tools and their fields."],
  ],
  "use/transcripts": [
    ["use/notes", "The steps after an import."],
    ["troubleshooting", "When a video will not load."],
  ],
  "use/quizzes": [
    ["use/export", "Print the quiz."],
    ["reference/files", "Where the quiz is saved."],
  ],
  "use/export": [
    ["reference/configuration", "Choose the browser used for PDF."],
    ["reference/files", "Where exports are written."],
  ],
  "reference/cli": [
    ["reference/mcp-tools", "The same operations as MCP tools."],
    ["reference/errors", "What the exit codes mean."],
  ],
  "reference/mcp-tools": [
    ["reference/cli", "The same operations from a shell."],
    ["reference/errors", "Error codes the tools return."],
  ],
  "reference/configuration": [
    ["reference/files", "The output folder and layout."],
    ["reference/privacy", "What is sent where."],
  ],
  "reference/files": [
    ["reference/configuration", "Change the folders."],
    ["use/export", "Exports beside the Markdown."],
  ],
  "reference/errors": [
    ["troubleshooting", "Fixes by symptom."],
    ["reference/cli", "Exit codes per error."],
  ],
  "reference/privacy": [
    ["reference/configuration", "Cookie file and proxy."],
    ["reference/contributing", "How to contribute."],
  ],
  "reference/contributing": [
    ["reference/cli", "The commands you will run."],
    ["reference/mcp-tools", "The public tool schemas."],
  ],
};
