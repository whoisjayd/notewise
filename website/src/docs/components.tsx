// What docs pages may use in MDX.
/* eslint-disable react-refresh/only-export-components */
import {
  Children,
  isValidElement,
  useRef,
  type ComponentProps,
  type CSSProperties,
  type ReactElement,
  type ReactNode,
} from "react";

import { CopyButton } from "@/components/Copyable";
import { Tabs as TabList } from "@/components/Tabs";
import { useCopyFeedback } from "@/lib/useCopyFeedback";

function Pre({ "data-file": file, ...props }: ComponentProps<"pre"> & { "data-file"?: string }) {
  const ref = useRef<HTMLPreElement>(null);
  const button = (
    <CopyButton text={() => ref.current?.textContent ?? ""} label={file ? file : "code"} />
  );
  return (
    <div className="code" data-titled={file ? "" : undefined}>
      {file && (
        <div className="code-bar">
          <span translate="no">{file}</span>
          {button}
        </div>
      )}
      <pre ref={ref} tabIndex={0} {...props} />
      {!file && button}
    </div>
  );
}

/** Page links in MDX are written from the docs root; `/#x` is the home page. */
function Anchor({ href = "", ...props }: ComponentProps<"a">) {
  const site = /^\/(?:#|docs|install|sample|img|llms)/.test(href);
  const local = href.startsWith("/") && !site;
  return <a href={local ? `/docs${href === "/" ? "" : href}` : href} {...props} />;
}

function Table(props: ComponentProps<"table">) {
  return (
    <div className="table-scroll" tabIndex={0} role="group" aria-label="Table">
      <table {...props} />
    </div>
  );
}

function Heading(level: "h2" | "h3" | "h4") {
  return function AnchoredHeading({ id, children }: ComponentProps<"h2">) {
    const Tag = level;
    const { copy, copyState } = useCopyFeedback();
    return (
      <Tag id={id}>
        <a
          href={`#${id}`}
          onClick={() => void copy(`${location.origin}${location.pathname}#${id}`)}
        >
          {children}
        </a>
        <span className="linked" aria-live="polite">
          {copyState === "copied" ? "Link copied" : ""}
        </span>
      </Tag>
    );
  };
}

function Steps({ children }: { children: ReactNode; titleSize?: string }) {
  return <ol className="doc-steps">{children}</ol>;
}

function Step({ title, children }: { title: string; children: ReactNode }) {
  return (
    <li>
      <p className="step-title">{title}</p>
      {children}
    </li>
  );
}

function Tab({ children }: { title: string; children: ReactNode }) {
  return <>{children}</>;
}

function Tabs({ children }: { children: ReactNode }) {
  const tabs = Children.toArray(children).filter(isValidElement) as ReactElement<{
    title: string;
    children: ReactNode;
  }>[];
  return (
    <TabList
      label={tabs.map((tab) => tab.props.title).join(", ")}
      tabs={tabs.map((tab) => ({
        id: tab.props.title,
        label: tab.props.title,
        content: tab.props.children,
      }))}
    />
  );
}

function AccordionGroup({ children }: { children: ReactNode }) {
  return <div className="folds">{children}</div>;
}

function Accordion({ title, children }: { title: string; children: ReactNode; icon?: string }) {
  return (
    <details>
      <summary>{title}</summary>
      {children}
    </details>
  );
}

const CALLOUT_ICONS: Record<string, string> = {
  Note: "M8 7h8M8 11h8M8 15h5M5 3h14v18H5z",
  Info: "M12 11v6M12 7.5v.01M12 3a9 9 0 100 18 9 9 0 000-18z",
  Tip: "M9 18h6M10 21h4M12 3a6 6 0 00-3.5 10.900c.6.5 1 1.200 1 2.100h5c0-.9.4-1.600 1-2.100A6 6 0 0012 3z",
  Check: "M5 12.500l4.500 4.500L19 7.500",
  Warning: "M12 4l9 16H3zM12 10v4.500M12 17.500v.01",
};

function Callout(label: string) {
  return function CalloutBox({ children }: { children: ReactNode }) {
    return (
      <div className="callout" data-kind={label.toLowerCase()} role="note">
        <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
          <path d={CALLOUT_ICONS[label]} />
        </svg>
        <div>
          <strong className="callout-label">{label}</strong>
          {children}
        </div>
      </div>
    );
  };
}

/** A grid of links to pages. */
function Cards({ children }: { children: ReactNode }) {
  return <div className="cards">{children}</div>;
}

function Card({ title, href, children }: { title: string; href: string; children: ReactNode }) {
  return (
    <a className="card" href={href.startsWith("/") ? `/docs${href}` : href}>
      <strong>{title}</strong>
      <span>{children}</span>
    </a>
  );
}

/** A short label, such as the version that added a feature. */
function Badge({ tone, children }: { tone?: "accent"; children: ReactNode }) {
  return (
    <span className="badge" data-tone={tone}>
      {children}
    </span>
  );
}

/** What a tool touches, as chips under its heading. */
function Meta({ items }: { items: string[] }) {
  const tone = (item: string) =>
    item.includes("YouTube") ? "network" : item.includes("Replaces") ? "writes" : "quiet";
  return (
    <ul className="meta" aria-label="What it touches">
      {items.map((item) => (
        <li key={item} data-tone={tone(item)}>
          {item}
        </li>
      ))}
    </ul>
  );
}

/** Puts two or three blocks side by side, stacked on a narrow screen. */
function Columns({ cols = 2, children }: { cols?: 2 | 3; children: ReactNode }) {
  return (
    <div className="columns" style={{ "--columns": cols } as CSSProperties}>
      {children}
    </div>
  );
}

/** A labelled list of ParamFields, such as a tool's arguments. */
function Params({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="params" role="group" aria-label={label}>
      <p className="params-label">{label}</p>
      {children}
    </div>
  );
}

/** What a tool or command returns, as a labelled paragraph. */
function Returns({ children }: { children: ReactNode }) {
  return (
    <div className="returns">
      <p className="params-label">Returns</p>
      <div>{children}</div>
    </div>
  );
}

function ParamField({
  path,
  type,
  default: fallback,
  required,
  children,
}: {
  path: string;
  type?: string;
  default?: string;
  required?: boolean;
  children?: ReactNode;
}) {
  return (
    <div className="param" id={path}>
      <p className="param-head">
        <code translate="no">{path}</code>
        {type && <span className="param-type">{type}</span>}
        {required && <span className="param-required">required</span>}
        {fallback !== undefined && (
          <span className="param-default">
            default <code translate="no">{fallback}</code>
          </span>
        )}
      </p>
      {children && <div className="param-body">{children}</div>}
    </div>
  );
}

function Tree({ children }: { children: ReactNode }) {
  return (
    <ul className="tree" translate="no">
      {children}
    </ul>
  );
}

Tree.Folder = function Folder({
  name,
  children,
}: {
  name: string;
  children?: ReactNode;
  defaultOpen?: boolean;
}) {
  return (
    <li data-folder="">
      {name}/<ul>{children}</ul>
    </li>
  );
};

Tree.File = function File({ name, highlight }: { name: string; highlight?: boolean }) {
  return <li data-highlight={highlight ? "" : undefined}>{name}</li>;
};

function Frame({ caption, children }: { caption?: string; children: ReactNode }) {
  return (
    <figure className="frame">
      {children}
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  );
}

function Prompt({
  description,
  children,
}: {
  description: string;
  children: ReactNode;
  actions?: string[];
}) {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div className="code prompt-block" data-titled="">
      <div className="code-bar">
        <span>{description}</span>
        <CopyButton text={() => ref.current?.textContent?.trim() ?? ""} label="prompt" />
      </div>
      <div className="prompt" ref={ref}>
        {children}
      </div>
    </div>
  );
}

export const mdxComponents = {
  pre: Pre,
  a: Anchor,
  table: Table,
  h2: Heading("h2"),
  h3: Heading("h3"),
  h4: Heading("h4"),
  Steps,
  Step,
  Tabs,
  Tab,
  AccordionGroup,
  Accordion,
  Warning: Callout("Warning"),
  Note: Callout("Note"),
  Tip: Callout("Tip"),
  Info: Callout("Info"),
  Check: Callout("Check"),
  Badge,
  Columns,
  Meta,
  Cards,
  Card,
  Params,
  Returns,
  ParamField,
  Tree,
  Frame,
  Prompt,
};
