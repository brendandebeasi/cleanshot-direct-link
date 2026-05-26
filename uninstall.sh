#!/usr/bin/env bash
# Stop and remove the CleanShot direct-link clipboard watcher LaunchAgent.
# Leaves the cloned repo files in place; delete the folder to remove them.
set -euo pipefail

LABEL="com.cleanshot.directlink.watcher"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$PLIST"
echo "Uninstalled. The watcher is stopped and won't start at login."
