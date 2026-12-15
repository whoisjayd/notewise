// Old documentation URLs, relative to /docs. Order matters only for the prefixes.
const EXACT: Record<string, string> = {
  "start/install": "",
  "start/quickstart": "",
  quickstart: "",
  installation: "/#install",
  "getting-started/installation": "/#install",
  "getting-started/quickstart": "",
  "getting-started/configuration": "reference/configuration",
  config: "reference/configuration",
  "config/configuration": "reference/configuration",
  configuration: "reference/configuration",
  "config/providers": "migrate",
  "config/oauth": "migrate",
  "operate/commands": "reference/cli",
  "operate/cache-logs-history": "reference/files",
  "operate/troubleshooting": "troubleshooting",
  "understand/pipeline-output": "reference/files",
  "understand/storage-events": "reference/files",
  "understand/website-docs": "reference/contributing",
  "understand/development": "reference/contributing#architecture",
  "use/process": "use/notes",
  "explain/long-videos": "explain/parts",
  "use/playlists-batches": "use/playlists",
  "use/private-docker": "migrate",
  "reference/output-and-storage": "reference/files",
  "reference/errors-and-events": "troubleshooting",
  "how-it-works/architecture": "reference/contributing#architecture",
  "how-it-works/pipeline": "reference/contributing#architecture",
  "how-it-works/providers": "migrate",
  "guides/single-video": "use/notes",
  "guides/playlists-and-batch": "use/playlists",
  "guides/private-videos": "reference/configuration",
  "guides/docker": "migrate",
  "guides/cache-and-logs": "reference/files",
  "guides/troubleshooting": "troubleshooting",
  "core-concepts/processing-model": "reference/contributing#architecture",
  "core-concepts/providers": "migrate",
  "workflows/process-videos": "use/notes",
  "workflows/private-videos": "reference/configuration",
  "workflows/docker-automation": "migrate",
  "advanced/internals": "reference/contributing#architecture",
};

const PREFIXES: readonly [string, string][] = [
  ["cli/", "reference/cli"],
  ["development/", "reference/contributing#architecture"],
];

/** The new address of an old docs path, or undefined. */
export function redirectFor(path: string): string | undefined {
  const renamed = /^yt[-_]study(?:\/|$)/.exec(path);
  if (renamed) {
    const rest = path.slice(renamed[0].length);
    return redirectFor(rest) ?? (rest ? `/docs/${rest}` : "/docs");
  }
  if (path === "sitemap.xml") return "/sitemap.xml";
  const target = EXACT[path] ?? PREFIXES.find(([prefix]) => `${path}/`.startsWith(prefix))?.[1];
  if (target === undefined) return undefined;
  if (target.startsWith("/")) return target;
  return target ? `/docs/${target}` : "/docs";
}
