// What docs pages may use in MDX.
/* eslint-disable react-refresh/only-export-components */
import {
  Children,
  isValidElement,
  useRef,
  type ComponentProps,
  type ReactElement,
  type ReactNode,
} from "react";

import { Tabs as TabList } from "@/components/Tabs";
import { useCopyFeedback } from "@/lib/useCopyFeedback";

const COPY_LABEL = { idle: "Copy", copied: "Copied", failed: "Copy failed" } as const;

function Pre({ "data-file": file, ...props }: ComponentProps<"pre"> & { "data-file"?: string }) {
  const ref = useRef<HTMLPreElement>(null);
  const { copy, copyState } = useCopyFeedback();
  return (
    <div className="code">
      <div className="code-bar">
        <span translate="no">{file}</span>
        <button type="button" onClick={() => copy(ref.current?.textContent ?? "")}>
          {COPY_LABEL[copyState]}
          <span className="sr-only"> code</span>
        </button>
      </div>
      <pre ref={ref} {...props} />
    </div>
  );
}

/** Page links in MDX are written from the docs root; `/#x` is the home page. */
function Anchor({ href = "", ...props }: ComponentProps<"a">) {
  const local = href.startsWith("/") && !href.startsWith("/#") && !href.startsWith("/docs");
  return <a href={local ? `/docs${href === "/" ? "" : href}` : href} {...props} />;
}

function Table(props: ComponentProps<"table">) {
  return (
    <div className="table-scroll" tabIndex={0} role="group" aria-label="Table">
      <table {...props} />
    </div>
  );
}

function Heading(level: "h2" | "h3") {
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

function Steps({ children }: { children: ReactNode }) {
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

function Accordion({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details>
      <summary>{title}</summary>
      {children}
    </details>
  );
}

function Callout(label: string) {
  return function CalloutBox({ children }: { children: ReactNode }) {
    return (
      <div className="callout" role="note">
        <strong>{label}</strong>
        <div>{children}</div>
      </div>
    );
  };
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
      <p>
        <code translate="no">{path}</code>
        {type && <span>{type}</span>}
        {required && <span>required</span>}
        {fallback !== undefined && (
          <span>
            default <code translate="no">{fallback}</code>
          </span>
        )}
      </p>
      {children}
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

Tree.Folder = function Folder({ name, children }: { name: string; children?: ReactNode }) {
  return (
    <li>
      {name}/<ul>{children}</ul>
    </li>
  );
};

Tree.File = function File({ name }: { name: string }) {
  return <li>{name}</li>;
};

function Frame({ caption, children }: { caption?: string; children: ReactNode }) {
  return (
    <figure className="frame">
      {children}
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  );
}

function Prompt({ description, children }: { description: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const { copy, copyState } = useCopyFeedback();
  return (
    <div className="code">
      <div className="code-bar">
        <span>{description}</span>
        <button type="button" onClick={() => copy(ref.current?.textContent?.trim() ?? "")}>
          {COPY_LABEL[copyState]}
          <span className="sr-only"> prompt</span>
        </button>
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
  Steps,
  Step,
  Tabs,
  Tab,
  AccordionGroup,
  Accordion,
  Warning: Callout("Warning"),
  Note: Callout("Note"),
  ParamField,
  Tree,
  Frame,
  Prompt,
};
