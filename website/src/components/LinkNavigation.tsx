import { useRouter } from "@tanstack/react-router";
import { useEffect } from "react";

// Addresses that are files: the browser should open or download them itself.
const FILE = /^\/sample\/|\.(md|txt|pdf|docx|html|png|svg|webp|ico|webmanifest)$/;

function pageLink(target: EventTarget | null) {
  const anchor = target instanceof Element ? target.closest("a[href]") : null;
  if (!(anchor instanceof HTMLAnchorElement)) return null;
  if (anchor.target || anchor.hasAttribute("download")) return null;
  if (anchor.origin !== location.origin || FILE.test(anchor.pathname)) return null;
  // A jump within the same page stays the browser's job.
  if (anchor.pathname === location.pathname && anchor.hash) return null;
  return anchor;
}

/** Arrow keys belong to whatever already uses them. */
function takesArrows(target: EventTarget | null) {
  return (
    target instanceof Element &&
    target.closest("input, textarea, select, pre, .table-scroll, [role=tablist], dialog, [popover]")
  );
}

/**
 * Turns ordinary links into in-place page changes, and lets the left and right
 * arrow keys walk the docs. Links stay real links, so they work without script.
 */
export function LinkNavigation() {
  const router = useRouter();

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (event.defaultPrevented || event.button !== 0) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const anchor = pageLink(event.target);
      if (!anchor) return;
      event.preventDefault();
      document.querySelector<HTMLElement>("[popover]:popover-open")?.hidePopover();
      router.history.push(anchor.pathname + anchor.search + anchor.hash);
    };

    const onIntent = (event: Event) => {
      const anchor = pageLink(event.target);
      if (anchor) void router.preloadRoute({ to: anchor.pathname }).catch(() => {});
    };

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.defaultPrevented || takesArrows(event.target)) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const rel = { ArrowLeft: "prev", ArrowRight: "next" }[event.key];
      if (rel) document.querySelector<HTMLAnchorElement>(`.pager a[rel="${rel}"]`)?.click();
    };

    window.addEventListener("click", onClick);
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerover", onIntent);
    document.addEventListener("focusin", onIntent);
    // Screen readers and the keyboard start at the new page's content.
    const unsubscribe = router.subscribe("onRendered", (event) => {
      if (event.pathChanged && event.fromLocation && !event.toLocation.hash) {
        requestAnimationFrame(() => document.querySelector("main")?.focus({ preventScroll: true }));
      }
    });

    return () => {
      window.removeEventListener("click", onClick);
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerover", onIntent);
      document.removeEventListener("focusin", onIntent);
      unsubscribe();
    };
  }, [router]);

  return null;
}
