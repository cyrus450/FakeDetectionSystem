#!/bin/zsh
set -eu
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -c 'import keyring.backends.macOS' 2>/dev/null; then
  echo 'Install the updated project requirements before setting up Gmail.'
  exit 1
fi
exec .venv/bin/python -m scripts.setup_gmail
