#!/usr/bin/env bash
# Bring the UI kit here up to date with Hyprapp, where it is kept: the kit as
# last pushed there is copied in, tested and committed by Hyprapp's own
# tools/ui-kit.py. redeploy.sh runs this first. Fails when a newer kit could
# not be taken; without Hyprapp, or offline, the copy here is simply kept.
#
#   tools/pull-kit.sh        # HYPRAPP=<folder> when it isn't beside this one
set -euo pipefail
cd "$(dirname "$0")/.."

hyprapp=${HYPRAPP:-../hyprapp}
if [ ! -f "$hyprapp/tools/ui-kit.py" ]; then
    echo "UI kit: no Hyprapp checkout at $hyprapp, so it stays as it is"
    exit 0
fi
if ! GIT_TERMINAL_PROMPT=0 git -C "$hyprapp" fetch -q origin 2>/dev/null; then
    echo "UI kit: Hyprapp's repository can't be reached, so it stays as it is"
    exit 0
fi
python3 "$hyprapp/tools/ui-kit.py" sync "$PWD"
