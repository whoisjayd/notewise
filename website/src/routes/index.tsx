import { createFileRoute } from "@tanstack/react-router";

import { HomePage } from "@/components/HomePage";
import { SITE_URL } from "@/lib/siteMeta";

export const Route = createFileRoute("/")({
  head: () => ({ links: [{ rel: "canonical", href: SITE_URL }] }),
  component: HomePage,
});
