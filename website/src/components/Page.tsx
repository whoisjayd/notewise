import type { ReactNode } from "react";

import { SITE_NAV } from "@/lib/siteNav";
import { Brand } from "./Brand";
import { SiteFooter } from "./SiteFooter";
import { SiteHeader } from "./SiteHeader";
import { ThemeToggle } from "./ThemeToggle";

const RAIL_NAV = [...SITE_NAV, ["Contribute", "/docs/reference/contributing"]] as const;

/** Left rail, header, main landmark and footer shared by every page outside the docs. */
export function Page({ children, current }: { children: ReactNode; current?: string }) {
  return (
    <div className="shell">
      <aside className="rail" aria-label="Site">
        <Brand />
        <nav aria-label="Primary">
          <ol>
            {RAIL_NAV.map(([name, href], index) => (
              <li key={name}>
                <a href={href} aria-current={name === current ? "page" : undefined}>
                  <span aria-hidden="true">[{index + 1}] </span>
                  {name}
                </a>
              </li>
            ))}
          </ol>
        </nav>
        <div className="rail-end">
          <ThemeToggle />
          <p>Apache-2.0</p>
        </div>
      </aside>
      <div className="column">
        <SiteHeader
          current={current}
          start={
            <p className="announce">
              <a href="/docs/migrate">
                NoteWise 2.0: your coding agent writes the notes. What changed from 1.x ›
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
