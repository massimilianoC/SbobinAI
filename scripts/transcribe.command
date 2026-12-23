#!/bin/sh
# macOS: double-click to install what is missing and start a guided transcription.
cd "$(dirname "$0")/.." || exit 1
python3 sbobinai.py "$@"
status=$?
printf '\nPress Enter to close. '
read -r _
exit $status
