import { SITE_URL } from "./siteMeta";

// The scripts ask PyPI for notewise>=2, which is not released yet.
const PENDING = "Works once 2.0 is on PyPI. Until then, use the uv command.";

export const installOptions = [
  {
    id: "preview",
    label: "uv",
    command: "uv tool install --compile-bytecode git+https://github.com/whoisjayd/notewise@v2",
    note: "Installs the 2.0 preview from GitHub. Works today.",
  },
  {
    id: "unix",
    label: "macOS and Linux",
    command: `curl -fsSL ${SITE_URL}/install | sh`,
    note: PENDING,
  },
  {
    id: "windows",
    label: "Windows",
    command: `irm "${SITE_URL}/install?shell=powershell" | iex`,
    note: PENDING,
  },
] as const;
