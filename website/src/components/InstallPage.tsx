import { GITHUB_URL, SITE_URL } from "@/lib/siteMeta";
import { Copyable } from "./Copyable";
import { InstallTabs } from "./InstallTabs";
import { Page } from "./Page";

const STEPS = [
  {
    title: "Install the command",
    text: "Use a command from the top of this page. The preview needs uv and Git, and uv installs Python 3.11 or newer if you have none. Then confirm the command runs.",
    code: null,
  },
  {
    title: "Connect your coding agent",
    text: "Preview the changes first. Without --dry-run, setup still lists them and asks before writing.",
    code: "notewise setup --dry-run\nnotewise setup",
  },
  {
    title: "Check the installation",
    text: "doctor prints one ok, warn or fail line for each check and changes nothing.",
    code: "notewise --version\nnotewise doctor",
  },
  {
    title: "Ask for notes",
    text: "Start a new agent session and give it a link.",
    code: "Make study notes from https://www.youtube.com/watch?v=pYT9F8_LFTM",
  },
] as const;

export function InstallPage() {
  return (
    <Page current="Install">
      <div className="hero">
        <h1>Install NoteWise</h1>
        <p className="lede">
          One command installs it. The script options run a script that you can{" "}
          <a href={`${GITHUB_URL}/tree/main/scripts`}>read first</a>.
        </p>
        <div className="hero-action">
          <InstallTabs />
        </div>
      </div>

      <section className="row" aria-labelledby="steps-heading">
        <h2 id="steps-heading">Four steps</h2>
        <ol className="start">
          {STEPS.map((step, index) => (
            <li key={step.title}>
              <h3>{step.title}</h3>
              <p>{step.text}</p>
              <div className="step-body">
                {index === 0 && <Copyable text="notewise --help" label="help command" />}
                {step.code && <Copyable text={step.code} label={`${step.title} command`} />}
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="row" aria-labelledby="script-heading">
        <h2 id="script-heading">Read the script</h2>
        <div>
          <p>
            Command line tools get the shell script from this same address. Add{" "}
            <code>?shell=powershell</code> for the Windows one.
          </p>
          <Copyable text={`curl -fsSL ${SITE_URL}/install`} label="script download command" />
        </div>
      </section>

      <section className="row" aria-labelledby="remove-heading">
        <h2 id="remove-heading">Remove it</h2>
        <div>
          <p>Take NoteWise out of your agents, then uninstall it. Your notes stay on disk.</p>
          <Copyable
            text={"notewise setup --remove\nuv tool uninstall notewise"}
            label="uninstall commands"
          />
          <p>
            <a href="/docs/troubleshooting">Something not working?</a>
          </p>
        </div>
      </section>
    </Page>
  );
}
