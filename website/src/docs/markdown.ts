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

const attribute = (tag: string, name: string) => new RegExp(`\\b${name}="([^"]*)"`).exec(tag)?.[1];

/** One line that is a component tag, as Markdown. Undefined drops the line. */
function tagToMarkdown(tag: string): string | undefined {
  const name = /^<([A-Z][\w.]*)/.exec(tag)?.[1] ?? "";
  const title = attribute(tag, "title");
  switch (name) {
    case "Step":
    case "Tab":
    case "Accordion":
    case "Card":
      return title ? `### ${title}` : undefined;
    case "Note":
    case "Info":
    case "Tip":
    case "Check":
    case "Warning":
      return `**${name}:**`;
    case "Params": {
      const label = attribute(tag, "label");
      return label ? `**${label}**` : undefined;
    }
    case "Returns": {
      const inline = /^<Returns>(.*)<\/Returns>$/.exec(tag)?.[1];
      return inline ? `**Returns** ${inline}` : "**Returns**";
    }
    case "ParamField": {
      const path = attribute(tag, "path");
      const facts = [
        attribute(tag, "type"),
        /\brequired\b/.test(tag.replace(/path="[^"]*"/, "")) ? "required" : undefined,
        attribute(tag, "default") === undefined
          ? undefined
          : `default ${attribute(tag, "default")}`,
      ].filter(Boolean);
      return `- \`${path}\`${facts.length ? ` (${facts.join(", ")})` : ""}`;
    }
    case "Meta": {
      const items = /items=\{(\[.*\])\}/.exec(tag)?.[1];
      try {
        return items ? `*${(JSON.parse(items) as string[]).join(", ")}*` : undefined;
      } catch {
        return undefined;
      }
    }
    case "Prompt": {
      const description = attribute(tag, "description");
      return description ? `**${description}:**` : undefined;
    }
    case "Frame": {
      const caption = attribute(tag, "caption");
      return caption ? `*${caption}*` : undefined;
    }
    case "Tree.File":
    case "Tree.Folder": {
      const file = attribute(tag, "name");
      return file ? `- ${file}${name === "Tree.Folder" ? "/" : ""}` : undefined;
    }
    default:
      return undefined;
  }
}

/** MDX to Markdown: component tags become headings or labels, links become absolute. */
export function toMarkdown(source: string) {
  const { title, description, body } = parsePage(source);
  let fenced = false;
  let depth = 0;
  let image: string[] | undefined;
  const lines: string[] = [];
  const strip = (line: string) => line.replace(new RegExp(`^ {0,${depth * 2}}`), "");
  for (const line of body.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (image) {
      image.push(trimmed);
      if (!trimmed.endsWith("/>")) continue;
      const tag = image.join(" ");
      image = undefined;
      if (!/hidden/.test(tag)) {
        const alt = attribute(tag, "alt") ?? "";
        const src = attribute(tag, "src") ?? "";
        lines.push(`![${alt}](${src.startsWith("/") ? SITE_URL + src : src})`);
      }
      continue;
    }
    if (trimmed.startsWith("```")) {
      lines.push(strip(line));
      fenced = !fenced;
      continue;
    }
    if (fenced) {
      lines.push(strip(line));
      continue;
    }
    if (trimmed === "<img") {
      image = [trimmed];
      continue;
    }
    if (/^<\/[A-Z][\w.]*>$/.test(trimmed)) {
      depth = Math.max(0, depth - 1);
      continue;
    }
    if (/^<[A-Z][\w.]*(\s[\s\S]*)?>$/.test(trimmed)) {
      const selfClosing = trimmed.endsWith("/>");
      const pair = /^<([A-Z][\w.]*)[^>]*>.*<\/\1>$/.test(trimmed);
      const text = tagToMarkdown(trimmed);
      if (text !== undefined) lines.push(text);
      if (!selfClosing && !pair) depth += 1;
      continue;
    }
    lines.push(strip(line));
  }
  const text = lines
    .join("\n")
    .replace(/\]\(\/#/g, `](${SITE_URL}/#`)
    .replace(/\]\(\/(install|sample|llms)/g, `](${SITE_URL}/$1`)
    .replace(/\]\(\/(?!\/|https?:)/g, `](${SITE_URL}/docs/`)
    .replace(/\n{3,}/g, "\n\n");
  return `# ${title}\n\n> ${description}\n\n${text.trim()}\n`;
}

export function pageUrl(slug: string) {
  return `${SITE_URL}${docsPath(slug)}`;
}
