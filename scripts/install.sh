#!/usr/bin/env sh
# Install NoteWise with uv. Safe to run again: it upgrades.
#
#   NOTEWISE_VERSION   install exactly this version
set -eu

UV_INSTALLER="https://astral.sh/uv/install.sh"

say() { printf '%s\n' "$*"; }
fail() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

install_uv() {
  if command -v curl >/dev/null 2>&1; then
    script=$(curl -LsSf "$UV_INSTALLER") || fail "could not download the uv installer"
  elif command -v wget >/dev/null 2>&1; then
    script=$(wget -qO- "$UV_INSTALLER") || fail "could not download the uv installer"
  else
    fail "curl or wget is required"
  fi
  printf '%s\n' "$script" | sh || fail "the uv installer failed"
  PATH="$HOME/.local/bin:$PATH"
}

# 1.x unpacked a standalone binary and linked it onto PATH. Left there, it
# would hide the new command. Notes and settings in ~/.notewise are not touched.
remove_old_binary() {
  app_dir="${NOTEWISE_APP_DIR:-$HOME/.local/share/notewise}"
  link="${NOTEWISE_INSTALL_DIR:-$HOME/.local/bin}/notewise"
  # Only a folder that is unmistakably the old bundle is deleted.
  [ -d "$app_dir/_internal" ] && [ -f "$app_dir/notewise" ] || return 0
  if [ -L "$link" ] && [ "$(readlink "$link")" = "$app_dir/notewise" ]; then
    rm -f "$link"
  fi
  rm -rf "$app_dir"
  say "Removed the NoteWise 1.x binary from $app_dir"
}

main() {
  command -v uv >/dev/null 2>&1 || install_uv
  command -v uv >/dev/null 2>&1 || fail "uv is not on PATH; open a new shell and run this again"

  # The 1.x link sits where uv puts the new command.
  force=""
  [ -d "${NOTEWISE_APP_DIR:-$HOME/.local/share/notewise}/_internal" ] && force="--force"

  if [ -n "${NOTEWISE_VERSION:-}" ]; then
    package="notewise==$NOTEWISE_VERSION"
  else
    package="notewise>=2"
  fi
  # shellcheck disable=SC2086 # empty means no argument at all
  uv tool install --python 3.13 --upgrade --compile-bytecode $force "$package" || fail "installation failed"
  # Only now: a failed install must leave 1.x working.
  remove_old_binary
  uv tool update-shell >/dev/null 2>&1 || true

  say ""
  say "NoteWise is installed. To connect it to your coding agents, run:"
  say "  notewise setup"
  say "Open a new shell first if the command is not found."
}

# Wrapped so a partly downloaded script does nothing.
main
