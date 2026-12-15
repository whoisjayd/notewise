import type { ReactNode } from "react";

import { GITHUB_URL } from "@/lib/siteMeta";
import { SITE_NAV } from "@/lib/siteNav";
import { Brand } from "./Brand";
import { SiteFooter } from "./SiteFooter";
import { SiteHeader } from "./SiteHeader";
import { ThemeToggle } from "./ThemeToggle";

/** Left rail, header, main landmark and footer shared by every page outside the docs. */
export function Page({ children, current }: { children: ReactNode; current?: string }) {
  return (
    <div className="shell">
      <aside className="rail" aria-label="Site">
        <div className="rail-head">
          <Brand />
        </div>
        <nav aria-label="Primary" className="rail-scroll">
          <ul className="doc-nav">
            {SITE_NAV.map(([name, href]) => (
              <li key={name}>
                <a href={href} aria-current={name === current ? "page" : undefined}>
                  {name}
                </a>
              </li>
            ))}
            <li>
              <a href={GITHUB_URL}>
                GitHub
                <span aria-hidden="true"> ↗</span>
              </a>
            </li>
          </ul>
        </nav>
        <div className="rail-end">
          <ThemeToggle />
        </div>
      </aside>
      <div className="column">
        <SiteHeader
          current={current}
          search
          start={
            <p className="announce">
              <a href="/docs/migrate">
                Version 2: your coding agent writes the notes. Coming from 1.x?
              </a>
            </p>
          }
        />
        <main id="main-content" tabIndex={-1}>
          {children}
        </main>
        <SiteFooter />
      </div>
    </div>
  );
}
