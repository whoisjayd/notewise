import { Link } from "@tanstack/react-router";

export function Brand() {
  return (
    <Link to="/" className="brand">
      <img src="/logo.svg" alt="" width="28" height="28" />
      <span translate="no">NoteWise</span>
    </Link>
  );
}
