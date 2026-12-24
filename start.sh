#!/bin/zsh
# Thin wrapper: delegates to the shared launcher (kill-port, venv, deps, run,
# open browser) so bugfixes there apply to every project automatically.
exec "$HOME/bin/dev-server-start" "$(cd "$(dirname "$0")" && pwd)" 8000 api.main:app
