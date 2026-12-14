import type { ReactNode } from "react";

import note from "@/content/noteSample.json";
import { GITHUB_URL } from "@/lib/siteMeta";
import { Copyable } from "./Copyable";
import { InstallTabs } from "./InstallTabs";
import { Page } from "./Page";
import { SessionSteps } from "./SessionSteps";
import { Tabs } from "./Tabs";

const PROMPT = `Make study notes from ${note.sourceUrl}`;

const FLOW = [
  ["You give a link", "A YouTube video with captions, or your own SRT, VTT or TXT transcript."],
  [
    "Your agent writes in parts",
    "It reads one part at a time, and each finished section is saved.",
  ],
  ["NoteWise builds the file", "Only when no part is missing. Markdown, then PDF, HTML or DOCX."],
] as const;

const FEATURES = [
  ["Resume", "Saved sections stay on disk for a later session.", "use/notes"],
  ["Playlists", "A checklist of videos, worked through one at a time.", "use/playlists"],
  ["Your transcripts", "SRT, VTT or TXT files work too.", "use/transcripts"],
  ["Quizzes", "Saved next to the notes when you ask for one.", "use/quizzes"],
  ["MCP server", "Nine tools over stdio.", "reference/mcp-tools"],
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
    "notewise setup can register Claude Code, Codex, Cursor and others. None has been tested end to end with the preview yet.",
  ],
  [
    "Can YouTube block it?",
    "Yes. YouTube can refuse requests from your network, and its terms restrict automated access.",
  ],
] as const;

function Stage(props: {
  title: string;
  text: string;
  href: string;
  action: string;
  children: ReactNode;
}) {
  return (
    <div className="stage">
      <div className="stage-media">{props.children}</div>
      <div className="stage-text">
        <h3>{props.title}</h3>
        <p>{props.text}</p>
        <a className="button" href={props.href}>
          {props.action}
        </a>
      </div>
    </div>
  );
}

export function HomePage() {
  const [firstPage, secondPage] = note.pages;
  return (
    <Page>
      <div className="hero">
        <h1>Study notes from a video, written by your coding agent</h1>
        <p className="lede">
          NoteWise is a command line tool and MCP server. It gives your agent a YouTube
          video&rsquo;s captions in parts, saves each section it writes, and builds the document
          only when every part has one.
        </p>
        <div className="hero-action" id="install">
          <InstallTabs />
          <p>
            Then run <code>notewise setup</code> to connect your agent.
          </p>
        </div>
      </div>

      <section className="sample" aria-labelledby="output-heading">
        <h2 id="output-heading" className="sr-only">
          What you get
        </h2>
        <Tabs
          label="Sample output"
          tabs={[
            {
              id: "pdf",
              label: "PDF",
              content: (
                <Stage
                  title={`${note.pageCount} page PDF`}
                  text={`From a ${note.length} lecture, with a contents list and timestamps.`}
                  href="/sample/bst-notes.pdf"
                  action="Open the PDF"
                >
                  <img {...firstPage!} loading="eager" />
                </Stage>
              ),
            },
            {
              id: "markdown",
              label: "Markdown",
              content: (
                <Stage
                  title="Markdown file"
                  text="A plain file on your disk, with review questions and a diagram."
                  href="/sample/bst-notes.md"
                  action="Download it"
                >
                  <img {...secondPage!} loading="lazy" />
                </Stage>
              ),
            },
            {
              id: "html",
              label: "HTML and DOCX",
              content: (
                <Stage
                  title="Web page or Word"
                  text="One self-contained HTML file with a dark mode, or a Word document."
                  href="/sample/bst-notes.html"
                  action="Open the HTML"
                >
                  <img
                    src="/sample/page-html.webp"
                    alt="The HTML export in a dark theme: title, contents list and first section."
                    width="720"
                    height="940"
                    loading="lazy"
                  />
                </Stage>
              ),
            },
          ]}
        />
        <p className="hint">
          Made from <a href={note.sourceUrl}>{note.title}</a>, a YouTube lecture. The notes are
          unedited.
        </p>
      </section>

      <section className="row" aria-labelledby="how-heading">
        <h2 id="how-heading">How it works</h2>
        <div>
          <p>
            NoteWise runs on your machine and keeps track of the work. Your agent does the writing,
            so there is no API key.
          </p>
          <ol className="flow">
            {FLOW.map(([name, text]) => (
              <li key={name}>
                <h3>{name}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
          <h3 className="sub">A real run on the same lecture</h3>
          <SessionSteps />
          <p className="hint">
            Some lines of the first output are left out, and the home folder is written as ~.
          </p>
        </div>
      </section>

      <section className="row" aria-labelledby="more-heading">
        <h2 id="more-heading">What else it does</h2>
        <ul className="cells">
          {FEATURES.map(([name, text, path]) => (
            <li key={name}>
              <a href={`/docs/${path}`}>
                <strong>{name}</strong>
                <span>{text}</span>
              </a>
            </li>
          ))}
        </ul>
      </section>

      <section className="row" aria-labelledby="start-heading">
        <h2 id="start-heading">Get started</h2>
        <ol className="start">
          <li>
            <h3>Install</h3>
            <p>One command, with uv or the install script.</p>
            <a className="button solid" href="#install">
              Install command
            </a>
          </li>
          <li>
            <h3>Connect your agent</h3>
            <p>It shows each change and asks before writing.</p>
            <a className="button" href="/docs/agents">
              Agent setup
            </a>
            <Copyable text="notewise setup" label="setup command" />
            <p>No agent has been tested end to end with the preview yet.</p>
          </li>
          <li>
            <h3>Ask for notes</h3>
            <p>Give your agent a link.</p>
            <a className="button" href="/docs/use/notes">
              How notes work
            </a>
            <Copyable text={PROMPT} label="example prompt" />
          </li>
        </ol>
      </section>

      <section className="row" aria-labelledby="know-heading">
        <h2 id="know-heading">Questions</h2>
        <div className="faq">
          {QUESTIONS.map(([question, answer]) => (
            <details key={question}>
              <summary>{question}</summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="final" aria-labelledby="final-heading">
        <h2 id="final-heading">Make notes from your next lecture</h2>
        <p>Free and open source under Apache-2.0. No account and no hosted service.</p>
        <p>
          <a className="button solid" href="/install">
            Install NoteWise
          </a>
          <a className="button" href="/docs">
            Read the docs
          </a>
          <a className="button" href={GITHUB_URL}>
            View on GitHub
          </a>
        </p>
      </section>
    </Page>
  );
}
