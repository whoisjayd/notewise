import { Page } from "./Page";

const PLACES = [
  ["Home", "/", "What NoteWise is and what it makes."],
  ["Install", "/install", "Commands for every system."],
  ["Documentation", "/docs", "Guides, concepts and reference."],
] as const;

export function NotFound() {
  return (
    <Page>
      <div className="wrap hero">
        <h1>Page not found</h1>
        <p className="lede">Nothing lives at this address. Try one of these.</p>
      </div>
      <div className="wrap">
        <ul className="cards">
          {PLACES.map(([name, href, text]) => (
            <li key={href}>
              <a href={href}>
                <strong>{name}</strong>
                <span>{text}</span>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </Page>
  );
}
