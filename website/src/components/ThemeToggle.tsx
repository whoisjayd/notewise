import { useSyncExternalStore } from "react";

const STORAGE_KEY = "nw-theme";
type Theme = "system" | "light" | "dark";

const THEMES: readonly { id: Theme; label: string; path: string }[] = [
  { id: "system", label: "System theme", path: "M3 5h18v11H3zM9 20h6M12 16v4" },
  {
    id: "light",
    label: "Light theme",
    path: "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19",
  },
  { id: "dark", label: "Dark theme", path: "M20 14.5A8.5 8.5 0 019.5 4a8.5 8.5 0 1010.5 10.5z" },
];

function stored(): Theme {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return value === "light" || value === "dark" ? value : "system";
  } catch {
    return "system";
  }
}

function apply(theme: Theme) {
  const dark =
    theme === "dark" || (theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
}

// The stored choice is external state: this tab's clicks and other tabs' both change it.
const listeners = new Set<() => void>();

function subscribe(notify: () => void) {
  const query = matchMedia("(prefers-color-scheme: dark)");
  const sync = () => {
    apply(stored());
    notify();
  };
  listeners.add(notify);
  query.addEventListener("change", sync);
  window.addEventListener("storage", sync);
  return () => {
    listeners.delete(notify);
    query.removeEventListener("change", sync);
    window.removeEventListener("storage", sync);
  };
}

function choose(next: Theme) {
  apply(next);
  try {
    if (next === "system") localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, next);
  } catch {
    // The theme still applies to this page when storage is blocked.
  }
  listeners.forEach((notify) => notify());
}

export function ThemeToggle() {
  // Unknown on the server, so nothing is pressed until the page has loaded.
  const theme = useSyncExternalStore(subscribe, stored, () => undefined);

  return (
    <div className="theme" role="group" aria-label="Theme">
      {THEMES.map((option) => (
        <button
          key={option.id}
          type="button"
          aria-label={option.label}
          title={option.label}
          aria-pressed={theme === option.id}
          onClick={() => choose(option.id)}
        >
          <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true">
            <path d={option.path} fill="none" stroke="currentColor" strokeWidth="1.8" />
          </svg>
        </button>
      ))}
    </div>
  );
}
