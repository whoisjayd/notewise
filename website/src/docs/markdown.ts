// Docs pages as plain Markdown: copy page, *.md URLs, llms.txt and search.
import { SITE_URL } from "@/lib/siteMeta";
import { docsPath } from "./nav";

export function parsePage(source: string) {
  const front = /^---\r?\n([\s\S]*?)\r?\n---\r?\n/.exec(source);
  const field = (name: string) =>
    new RegExp(`^${name}:\\s*"?(.*?)"?\\s*$`, "m").exec(front?.[1] ?? "")?.[1] ?? "";
  return {
    title: field("title"),
    description: field("description"),
    body: source.slice(front?.[0].length ?? 0),
  };
}

/** MDX to Markdown: component tags become headings or disappear, links become absolute. */
export function toMarkdown(source: string) {
  const { title, description, body } = parsePage(source);
  let fenced = false;
  const lines: string[] = [];
  for (const line of body.split(/\r?\n/)) {
    if (/^\s*```/.test(line)) fenced = !fenced;
    if (fenced || /^\s*```/.test(line)) {
      lines.push(line.replace(/^ {4}/, ""));
      continue;
    }
    const titled = /^\s*<(?:Step|Tab|Accordion)\s+title="([^"]*)"/.exec(line);
    const param = /^\s*<ParamField\s+path="([^"]*)"/.exec(line);
    const file = /^\s*<Tree\.(?:File|Folder)\s+name="([^"]*)"/.exec(line);
    if (titled) lines.push(`### ${titled[1]}`);
    else if (param) lines.push(`### \`${param[1]}\``);
    else if (file) lines.push(`- ${file[1]}`);
    else if (!/^\s*<\/?[A-Z][\w.]*[^>]*>\s*$|^\s*<img /.test(line)) {
      lines.push(line.replace(/^ {2,4}(?![-*\d\s])/, ""));
    }
  }
  const text = lines
    .join("\n")
    .replace(/\]\(\/#/g, `](${SITE_URL}/#`)
    .replace(/\]\(\/(?!\/)/g, `](${SITE_URL}/docs/`)
    .replace(/\n{3,}/g, "\n\n");
  return `# ${title}\n\n> ${description}\n\n${text.trim()}\n`;
}

export function pageUrl(slug: string) {
  return `${SITE_URL}${docsPath(slug)}`;
}
