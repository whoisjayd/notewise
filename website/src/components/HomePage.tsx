import note from "@/content/noteSample.json";
import { GITHUB_URL } from "@/lib/siteMeta";
import { InstallTabs } from "./InstallTabs";
import { Page } from "./Page";

const FLOW = [
  ["You give a link", "A YouTube video with captions, or your own SRT, VTT or TXT transcript."],
  [
    "Your agent writes in parts",
    "It reads one part at a time, and each finished section is saved.",
  ],
  ["NoteWise builds the file", "Only when no part is missing. Markdown, then PDF, HTML or DOCX."],
] as const;

const FEATURES = [
  ["Playlists", "A checklist of videos, worked through one at a time.", "use/playlists"],
  ["Your transcripts", "SRT, VTT or TXT files work too.", "use/transcripts"],
  ["Quizzes", "Saved next to the notes when you ask for one.", "use/quizzes"],
  [
    "Long videos",
    "Parts of about 14,000 bytes, so hours of lecture stay consistent.",
    "use/long-videos",
  ],
  ["MCP server", "Twelve tools over stdio.", "reference/mcp-tools"],
  ["Command line", "The same operations, with JSON output.", "reference/cli"],
] as const;

const QUESTIONS = [
  [
    "Does it need an API key?",
    "No. Your coding agent does the writing with the model you already use.",
  ],
  [
    "Which videos work?",
    "YouTube videos that have captions. NoteWise does not transcribe audio, so for anything else bring an SRT, VTT or TXT transcript.",
  ],
  [
    "Are the notes any good?",
    "NoteWise checks that every part has a section, not how good the writing is. That depends on your agent\u2019s model. Read the sample before you decide.",
  ],
  [
    "Which agents work with it?",
    "notewise setup can register Claude Code, Codex, Cursor and others. Setup is tested with Claude Code, Codex and OpenCode.",
  ],
  [
    "Can YouTube block it?",
    "Yes. YouTube can refuse requests from your network, and its terms restrict automated access.",
  ],
] as const;

function Section({
  id,
  title,
  intro,
  children,
}: {
  id: string;
  title: string;
  intro?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="band" aria-labelledby={id}>
      <div className="wrap">
        <div className="section-head">
          <h2 id={id}>{title}</h2>
          {intro && <p>{intro}</p>}
        </div>
        {children}
      </div>
    </section>
  );
}

export function HomePage() {
  const [firstPage] = note.pages;
  return (
    <Page>
      <div className="wrap hero">
        <div className="hero-text">
          <h1>Study notes from a video, written by your coding agent</h1>
          <p className="lede">
            NoteWise gives your agent a YouTube video&rsquo;s captions in parts, saves each section
            it writes, and builds the document only when every part has one. No API key.
          </p>
          <div className="hero-action" id="install">
            <InstallTabs />
            <p className="hint">
              Then run <code>notewise setup</code> to connect your agent.
            </p>
          </div>
          <p className="hero-links">
            <a className="button" href="/docs/learn/first-notes">
              Make your first notes
            </a>
            <a className="button" href="/docs">
              Read the docs
            </a>
          </p>
        </div>
        <figure className="hero-figure">
          <a href="/sample/bst-notes.pdf">
            <img {...firstPage!} loading="eager" />
          </a>
          <figcaption>
            Page 1 of {note.pageCount}, from a {note.length} lecture:{" "}
            <a href={note.sourceUrl}>{note.title}</a>. The notes are unedited.
          </figcaption>
        </figure>
      </div>

      <Section
        id="how-heading"
        title="How it works"
        intro="NoteWise runs on your machine and keeps track of the work. Your agent does the writing."
      >
        <ol className="flow">
          {FLOW.map(([name, text], index) => (
            <li key={name}>
              <span className="flow-number" aria-hidden="true">
                {index + 1}
              </span>
              <h3>{name}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </Section>

      <Section id="more-heading" title="What it does">
        <ul className="features">
          {FEATURES.map(([name, text, path]) => (
            <li key={name}>
              <a href={`/docs/${path}`}>
                <strong>{name}</strong>
                <span>{text}</span>
              </a>
            </li>
          ))}
        </ul>
      </Section>

      <Section id="know-heading" title="Questions">
        <div className="faq">
          {QUESTIONS.map(([question, answer]) => (
            <details key={question}>
              <summary>{question}</summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </Section>

      <section className="final" aria-labelledby="final-heading">
        <div className="wrap">
          <h2 id="final-heading">Make notes from your next lecture</h2>
          <p>Free and open source under Apache-2.0. No account and no hosted service.</p>
          <p className="actions">
            <a className="button solid" href="/install">
              Install NoteWise
            </a>
            <a className="button" href={GITHUB_URL}>
              View on GitHub
            </a>
          </p>
        </div>
      </section>
    </Page>
  );
}
