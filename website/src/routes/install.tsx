import { createFileRoute } from "@tanstack/react-router";

import { InstallPage } from "@/components/InstallPage";
import { SITE_URL } from "@/lib/siteMeta";
import posixInstaller from "../../../scripts/install.sh?raw";
import powershellInstaller from "../../../scripts/install.ps1?raw";

function wantsPowerShell(request?: Request) {
  const userAgent = request?.headers.get("user-agent")?.toLowerCase() ?? "";
  const url = request ? new URL(request.url) : undefined;

  return (
    url?.searchParams.get("shell") === "powershell" ||
    url?.searchParams.get("shell") === "pwsh" ||
    userAgent.includes("powershell") ||
    userAgent.includes("pwsh")
  );
}

function wantsHtml(request?: Request) {
  const accept = request?.headers.get("accept")?.toLowerCase() ?? "";
  const userAgent = request?.headers.get("user-agent")?.toLowerCase() ?? "";

  if (!accept.includes("text/html")) return false;
  return ![
    "curl",
    "wget",
    "powershell",
    "pwsh",
    "httpie",
    "python-requests",
    "go-http-client",
  ].some((agent) => userAgent.includes(agent));
}

function scriptResponse(body: string, shell: "sh" | "powershell") {
  return new Response(body, {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store",
      Pragma: "no-cache",
      Vary: "Accept, User-Agent",
      "X-Content-Type-Options": "nosniff",
      "Content-Disposition": `inline; filename="notewise-install.${shell === "sh" ? "sh" : "ps1"}"`,
    },
  });
}

export const Route = createFileRoute("/install")({
  head: () => ({
    meta: [
      { title: "Install NoteWise" },
      { property: "og:url", content: `${SITE_URL}/install` },
      {
        name: "description",
        content:
          "Install NoteWise on macOS, Linux or Windows, then connect your coding agent with notewise setup.",
      },
    ],
    links: [{ rel: "canonical", href: `${SITE_URL}/install` }],
  }),
  server: {
    handlers: {
      GET: ({ request, next }) => {
        if (wantsPowerShell(request)) {
          return scriptResponse(powershellInstaller, "powershell");
        }

        if (wantsHtml(request)) {
          return next();
        }

        return scriptResponse(posixInstaller, "sh");
      },
    },
  },
  component: InstallPage,
});
