import { GITHUB_URL, PYPI_URL } from "@/lib/siteMeta";

const COLUMNS = [
  [
    "Product",
    [
      ["Install", "/install"],
      ["Sample notes", "/sample/bst-notes.pdf"],
      ["Releases", `${GITHUB_URL}/releases`],
      ["PyPI", PYPI_URL],
    ],
  ],
  [
    "Docs",
    [
      ["Introduction", "/docs"],
      ["Connect your agent", "/docs/agents"],
      ["CLI", "/docs/reference/cli"],
      ["Troubleshooting", "/docs/troubleshooting"],
    ],
  ],
  [
    "Project",
    [
      ["GitHub", GITHUB_URL],
      ["Contributing", "/docs/reference/contributing"],
      ["Report a problem", `${GITHUB_URL}/issues`],
      ["Security", `${GITHUB_URL}/blob/main/SECURITY.md`],
    ],
  ],
  [
    "For machines",
    [
      ["llms.txt", "/llms.txt"],
      ["llms-full.txt", "/llms-full.txt"],
      ["Sitemap", "/sitemap.xml"],
    ],
  ],
] as const;

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="footer-grid">
        {COLUMNS.map(([title, links]) => (
          <nav key={title} aria-label={title}>
            <p className="label">{title}</p>
            <ul>
              {links.map(([name, href]) => (
                <li key={name}>
                  <a href={href}>{name}</a>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <p className="legal">
        An open-source tool by <a href="https://github.com/whoisjayd">whoisjayd</a>.{" "}
        <a href={`${GITHUB_URL}/blob/main/LICENSE`}>Apache-2.0</a>. Not affiliated with YouTube.
      </p>
    </footer>
  );
}
