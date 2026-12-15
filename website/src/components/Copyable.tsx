import { useCopyFeedback } from "@/lib/useCopyFeedback";

const LABEL = { idle: "Copy", copied: "Copied", failed: "Copy failed" } as const;

/** The small Copy button that floats over a code block. */
export function CopyButton({ text, label }: { text: () => string; label: string }) {
  const { copy, copyState } = useCopyFeedback();
  return (
    <>
      <button
        type="button"
        className="copy"
        data-state={copyState}
        onClick={() => copy(text())}
        aria-label={`Copy ${label}`}
      >
        {LABEL[copyState]}
      </button>
      <span className="sr-only" aria-live="polite">
        {copyState === "idle" ? "" : `${LABEL[copyState]}: ${label}`}
      </span>
    </>
  );
}

/** A command or config block with a copy button. */
export function Copyable({ text, label }: { text: string; label: string }) {
  return (
    <div className="code">
      <pre tabIndex={0} aria-label={label}>
        <code>{text}</code>
      </pre>
      <CopyButton text={() => text} label={label} />
    </div>
  );
}
