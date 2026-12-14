import { useRef, type KeyboardEvent } from "react";

/** Arrow, Home and End move between tabs, as the ARIA tabs pattern expects. */
export function useRovingKeys(
  count: number,
  selected: number,
  select: (index: number) => void,
  orientation: "horizontal" | "vertical" = "horizontal",
) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (event: KeyboardEvent) => {
    const next = (selected + 1) % count;
    const previous = (selected - 1 + count) % count;
    const targets: Record<string, number> = {
      [orientation === "vertical" ? "ArrowDown" : "ArrowRight"]: next,
      [orientation === "vertical" ? "ArrowUp" : "ArrowLeft"]: previous,
      Home: 0,
      End: count - 1,
    };
    const target = targets[event.key];
    if (target === undefined) return;
    event.preventDefault();
    select(target);
    refs.current[target]?.focus();
  };

  return { refs, onKeyDown };
}
