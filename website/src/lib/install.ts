import { SITE_URL } from "./siteMeta";

export const installOptions = [
  {
    id: "uv",
    label: "uv",
    command: "uv tool install --compile-bytecode notewise",
    note: "Installs from PyPI. uv brings its own Python if you need one.",
  },
  {
    id: "unix",
    label: "macOS and Linux",
    command: `curl -fsSL ${SITE_URL}/install | sh`,
    note: "Installs uv first if you do not have it.",
  },
  {
    id: "windows",
    label: "Windows",
    command: `irm "${SITE_URL}/install?shell=powershell" | iex`,
    note: "Installs uv first if you do not have it.",
  },
] as const;
