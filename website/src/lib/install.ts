import { SITE_URL } from "./siteMeta";

export const installOptions = [
  {
    id: "uv",
    label: "uv",
    command: "uv tool install --python 3.13 --compile-bytecode notewise",
    note: "Installs from PyPI. Needs Python 3.11 or newer; --python 3.13 makes uv fetch it if missing.",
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
