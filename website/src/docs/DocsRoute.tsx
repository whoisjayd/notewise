import { getRouteApi } from "@tanstack/react-router";
import { Suspense, use } from "react";

import { loadDocs } from "@/docs/content";
import { DocsPage } from "@/docs/DocsPage";
import type { DocsSlug } from "@/docs/nav";

const route = getRouteApi("/docs/$");

function Loaded({ slug }: { slug: DocsSlug }) {
  return <DocsPage slug={slug} page={use(loadDocs(slug))} />;
}

export function DocsRoute() {
  const { slug } = route.useLoaderData();
  return (
    <Suspense>
      <Loaded key={slug} slug={slug} />
    </Suspense>
  );
}
