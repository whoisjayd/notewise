import type { ReactNode } from "react";

import { Search } from "@/docs/Search";
import { GITHUB_URL } from "@/lib/siteMeta";
import { SITE_NAV } from "@/lib/siteNav";
import { Brand } from "./Brand";
import { ThemeToggle } from "./ThemeToggle";

function GitHubIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
      <path d="M12 .5C5.7.5.5 5.7.5 12c0 5 3.3 9.3 7.8 10.8.6.1.8-.2.8-.5v-2c-3.2.7-3.9-1.4-3.9-1.4-.5-1.3-1.3-1.7-1.3-1.7-1-.7.1-.7.1-.7 1.1.1 1.8 1.2 1.8 1.2 1 1.8 2.7 1.3 3.4 1 .1-.8.4-1.3.7-1.6-2.6-.3-5.3-1.3-5.3-5.7 0-1.3.5-2.3 1.2-3.1-.1-.3-.5-1.5.1-3.1 0 0 1-.3 3.2 1.2a11 11 0 015.8 0c2.2-1.5 3.2-1.2 3.2-1.2.6 1.6.2 2.8.1 3.1.8.8 1.2 1.8 1.2 3.1 0 4.4-2.7 5.4-5.3 5.7.4.4.8 1.1.8 2.2v3.3c0 .3.2.7.8.5A11.5 11.5 0 0023.5 12C23.5 5.7 18.3.5 12 .5z" />
    </svg>
  );
}

/** The row above the content column: tabs or an announcement on the left, actions on the right. */
export function SiteHeader({
  start,
  menu,
  current,
  search = false,
}: {
  start?: ReactNode;
  menu?: ReactNode;
  current?: string;
  search?: boolean;
}) {
  return (
    <header className="topbar">
      <div className="topbar-brand">
        <Brand />
      </div>
      <div className="topbar-start">{start}</div>
      <div className="topbar-actions">
        {search && <Search />}
        <a className="icon-button" href={GITHUB_URL} aria-label="NoteWise on GitHub">
          <GitHubIcon />
        </a>
        <button
          type="button"
          className="icon-button menu-button"
          popoverTarget="site-menu"
          aria-label="Menu"
        >
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 8h16M4 16h16" stroke="currentColor" strokeWidth="1.8" />
          </svg>
        </button>
      </div>
      <div popover="auto" id="site-menu" className="sheet">
        <nav aria-label="Menu">
          <ul className="doc-nav">
            {SITE_NAV.map(([name, href]) => (
              <li key={name}>
                <a href={href} aria-current={name === current ? "page" : undefined}>
                  {name}
                </a>
              </li>
            ))}
            <li>
              <a href={GITHUB_URL}>GitHub</a>
            </li>
          </ul>
        </nav>
        {menu}
        <ThemeToggle />
      </div>
    </header>
  );
}
