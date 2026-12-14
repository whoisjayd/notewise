import { getRouteApi } from "@tanstack/react-router";
import { Suspense, use } from "react";

import { loadDocs } from "@/docs/content";
import { DocsPage } from "@/docs/DocsPage";

const route = getRouteApi("/docs/$");

function Loaded({ slug }: { slug: string }) {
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
