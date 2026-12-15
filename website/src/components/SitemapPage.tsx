import { DOCS_NAV, DOCS_TITLES, docsPath } from "@/docs/nav";
import { Page } from "./Page";

const GROUPS = [
  [
    "Website",
    [
      ["Home", "/"],
      ["Install", "/install"],
    ],
  ],
  ...DOCS_NAV.map(
    (section) =>
      [
        section.group,
        section.pages.map((slug) => [DOCS_TITLES[slug]!, docsPath(slug)] as const),
      ] as const,
  ),
] as const;

export function SitemapPage() {
  return (
    <Page>
      <div className="wrap hero">
        <h1>Sitemap</h1>
        <p className="lede">
          Browsers get this list. Crawlers and command line tools get XML from the same address.
        </p>
      </div>
      <div className="wrap sitemap">
        {GROUPS.map(([title, entries]) => (
          <section key={title}>
            <h2>{title}</h2>
            <ul>
              {entries.map(([name, path]) => (
                <li key={path}>
                  <a href={path}>{name}</a>
                  <span>{path}</span>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </Page>
  );
}
