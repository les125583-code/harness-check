#!/bin/bash
# Harness Check installer launcher for macOS. Double-click to install, or run in Terminal:
#   bash install.sh check | bash install.sh uninstall
cd "$(dirname "$0")" || exit 1
bash ./install.sh "$@"
status=$?
if [ $# -eq 0 ]; then echo; read -r -p "Press Return to close this window." _; fi
exit $status
