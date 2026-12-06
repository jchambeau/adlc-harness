#!/bin/sh
# Install the ADLC harness for opencode (and the `adlc` CLI for everyone).
# Claude Code users: install the plugin instead (see README), which also brings the hooks.
#
#   ./install.sh            # CLI + opencode skills and plugin (global)
#   ./install.sh --cli-only # just the `adlc` CLI
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"

echo "Installing the adlc CLI..."
if command -v pipx >/dev/null 2>&1; then
  pipx install --force "$HERE"
else
  python3 -m pip install --user --upgrade "$HERE"
fi

[ "${1:-}" = "--cli-only" ] && exit 0

OC="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
mkdir -p "$OC/skills" "$OC/plugins"
for d in "$HERE"/skills/*/; do
  name="$(basename "$d")"
  rm -rf "$OC/skills/$name"
  cp -R "$d" "$OC/skills/$name"
done
cp "$HERE/opencode/plugins/adlc-claims.js" "$OC/plugins/adlc-claims.js"
echo "opencode: skills copied to $OC/skills, claim plugin to $OC/plugins."
echo "Note: opencode also reads ~/.claude/skills; don't install the skills in both places."
