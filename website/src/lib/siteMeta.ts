export const SITE_URL = "https://notewise.click";
export const SITE_NAME = "NoteWise";
export const SITE_TITLE = "NoteWise: lecture notes your coding agent writes, with nothing skipped";
export const SITE_DESCRIPTION =
  "A local MCP server, Agent Skill and CLI. It fetches a video's captions part by part, saves what your coding agent writes, and will not assemble the document until every part has a section. No API key.";
export const GITHUB_URL = "https://github.com/whoisjayd/notewise";
export const PYPI_URL = "https://pypi.org/project/notewise/";
export const DOCS_URL = `${SITE_URL}/docs`;
export const X_PROFILE_URL = "https://x.com/whynotjaydeep";
export const OG_IMAGE = `${SITE_URL}/og-image.png`;

export function absoluteSiteUrl(path: string) {
  return `${SITE_URL}${path}`;
}

/** Where a docs page's source lives, on the branch this site was built from. */
export function editUrl(slug: string) {
  const branch = import.meta.env.VITE_DOCS_BRANCH || "main";
  return `${GITHUB_URL}/blob/${branch}/website/content/${slug}.mdx`;
}
