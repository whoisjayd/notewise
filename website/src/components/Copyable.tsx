import { useCopyFeedback } from "@/lib/useCopyFeedback";

/** A command or config block with a copy button. */
export function Copyable({ text, label }: { text: string; label: string }) {
  const { copy, copyState } = useCopyFeedback();
  const status = { idle: "Copy", copied: "Copied", failed: "Copy failed" }[copyState];

  return (
    <div className="copyable">
      <pre tabIndex={0} aria-label={label}>
        <code>{text}</code>
      </pre>
      <button type="button" onClick={() => copy(text)} aria-label={`Copy ${label}`}>
        {status}
      </button>
      <span className="sr-only" aria-live="polite">
        {copyState === "idle" ? "" : `${status}: ${label}`}
      </span>
    </div>
  );
}
