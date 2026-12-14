import { useId, useState } from "react";

import run from "@/content/run.json";
import { useRovingKeys } from "@/lib/useRovingKeys";

const PARTS = 6;

// `saved` is the part count less `missing_parts` in that command's real output.
interface Step {
  command: string;
  output: string;
  title: string;
  text: string;
  saved: number;
  refused?: boolean;
}

const STEPS: Step[] = [
  {
    ...run.lookup,
    title: "Look up the video",
    text: "NoteWise reads the captions and splits them into parts.",
    saved: 0,
  },
  {
    ...run.save,
    title: "Save a section",
    text: "The agent writes one part and saves it. Parts 1 to 3 were saved the same way.",
    saved: 4,
  },
  {
    ...run.refusal,
    title: "Finalize too early",
    text: "Two parts have no section, so no document is built.",
    saved: 4,
    refused: true,
  },
  {
    ...run.lastSave,
    title: "Save the rest",
    text: "Part 5 is saved too, then part 6. Nothing is missing.",
    saved: PARTS,
  },
  {
    ...run.finalize,
    title: "Build the document",
    text: "The sections are joined into one Markdown file.",
    saved: PARTS,
  },
];

function Line({ text }: { text: string }) {
  const field = /^([a-z_]+): (.*)$/.exec(text);
  if (!field) return <span className="out">{text}</span>;
  return (
    <span className="out">
      <span className="key">{field[1]}: </span>
      {field[2]}
    </span>
  );
}

export function SessionSteps() {
  const [selected, setSelected] = useState(0);
  const { refs, onKeyDown } = useRovingKeys(STEPS.length, selected, setSelected, "vertical");
  const base = useId();

  return (
    <div className="walk">
      <div
        role="tablist"
        aria-label="Session steps"
        aria-orientation="vertical"
        onKeyDown={onKeyDown}
      >
        {STEPS.map((step, index) => (
          <button
            key={step.title}
            ref={(node) => {
              refs.current[index] = node;
            }}
            type="button"
            role="tab"
            id={`${base}-tab-${index}`}
            aria-selected={index === selected}
            aria-controls={`${base}-panel-${index}`}
            tabIndex={index === selected ? 0 : -1}
            data-refused={step.refused}
            onClick={() => setSelected(index)}
          >
            <span aria-hidden="true">0{index + 1}</span>
            {step.title}
          </button>
        ))}
      </div>
      {/* Every panel stays in the HTML, so the text is there without JavaScript. */}
      {STEPS.map((step, index) => (
        <div
          key={step.title}
          role="tabpanel"
          id={`${base}-panel-${index}`}
          aria-labelledby={`${base}-tab-${index}`}
          hidden={index !== selected}
          data-refused={step.refused}
        >
          <p>{step.text}</p>
          <pre tabIndex={0} aria-label={`Terminal: ${step.title}`} translate="no">
            <code>
              <b>$ {step.command}</b>
              {step.output.split("\n").map((line) => (
                <Line key={line} text={line} />
              ))}
            </code>
          </pre>
          <div className="walk-foot">
            <p className="meter">
              <span aria-hidden="true">
                {Array.from({ length: PARTS }, (_, part) => (
                  <i key={part} data-on={part < step.saved || undefined} />
                ))}
              </span>
              {step.saved} of {PARTS} parts saved
            </p>
            <button
              type="button"
              className="button"
              onClick={() => {
                const next = (index + 1) % STEPS.length;
                setSelected(next);
                refs.current[next]?.focus();
              }}
            >
              {index === STEPS.length - 1 ? "Start again" : "Next step"}
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
