import { execFileSync } from "node:child_process";
import path from "node:path";

import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import react from "@vitejs/plugin-react";
import { nitro } from "nitro/vite";
import { defineConfig, loadEnv } from "vite";

import { docsMdx } from "./mdx.config.ts";

/** The branch the "Edit on GitHub" links point at: set explicitly, else the CI branch, else the local one. */
function docsBranch(env: Record<string, string | undefined>) {
  const named =
    env.VITE_DOCS_BRANCH ||
    env.VERCEL_GIT_COMMIT_REF ||
    env.CF_PAGES_BRANCH ||
    env.GITHUB_HEAD_REF ||
    env.GITHUB_REF_NAME;
  if (named) return named;
  try {
    const local = execFileSync("git", ["rev-parse", "--abbrev-ref", "HEAD"], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 5000,
    }).trim();
    if (local && local !== "HEAD") return local;
  } catch {
    // Not a git checkout: use the default branch.
  }
  return "main";
}

export default defineConfig(({ mode }) => {
  const loadedEnv = loadEnv(mode, process.cwd(), "VITE_");
  const envDefine = Object.fromEntries(
    Object.entries(loadedEnv).map(([key, value]) => [
      `import.meta.env.${key}`,
      JSON.stringify(value),
    ]),
  );

  return {
    define: {
      ...envDefine,
      "import.meta.env.VITE_DOCS_BRANCH": JSON.stringify(docsBranch(process.env)),
    },
    resolve: {
      tsconfigPaths: true,
      alias: {
        "@": `${process.cwd()}/src`,
      },
      dedupe: ["react", "react-dom", "react/jsx-runtime", "react/jsx-dev-runtime"],
    },
    server: {
      host: "::",
      port: 8080,
      // install.tsx pulls scripts/install.{sh,ps1} as ?raw from the repo
      // root, one level above this project's default (auto-detected) fs
      // boundary -- without this, the dev server 500s on every route.
      // Explicitly allow this project's own root too: setting `allow`
      // replaces Vite's auto-detected default rather than extending it, so
      // omitting it here would 403 every in-project request (node_modules
      // included) instead of just scoping the extra grant to scripts/.
      fs: {
        allow: [process.cwd(), path.resolve(process.cwd(), "../scripts")],
      },
    },
    plugins: [docsMdx(), tanstackStart(), nitro(), react({ include: /\.(mdx|tsx?|jsx?)$/ })],
  };
});
