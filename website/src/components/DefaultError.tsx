import { useRouter } from "@tanstack/react-router";

import { Page } from "./Page";

export function DefaultError({ error, reset }: { error: unknown; reset: () => void }) {
  const router = useRouter();

  return (
    <Page>
      <div className="wrap hero">
        <h1>This page failed to load</h1>
        <p className="lede">Try again. If it keeps failing, please report it on GitHub.</p>
        {import.meta.env.DEV && error instanceof Error && <pre>{error.message}</pre>}
        <button
          type="button"
          className="button solid"
          onClick={() => {
            void router.invalidate();
            reset();
          }}
        >
          Try again
        </button>
      </div>
    </Page>
  );
}
