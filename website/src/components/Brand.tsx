import { Link } from "@tanstack/react-router";

export function Brand() {
  return (
    <Link to="/" className="brand">
      <img src="/logo.svg" alt="" width="24" height="24" />
      <span translate="no">NoteWise</span>
    </Link>
  );
}
