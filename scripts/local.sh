#!/usr/bin/env bash
# Run a command from the repository with tools, caches and scratch space on this drive.
set -eu
cd "$(dirname "$0")/.."
state="$PWD/.jobpulse"
export HOME="$state/home" TMPDIR="$state/tmp" TMP="$state/tmp" TEMP="$state/tmp"
export XDG_CACHE_HOME="$state/cache" XDG_DATA_HOME="$state/data" XDG_CONFIG_HOME="$state/config"
export XDG_STATE_HOME="$state/state" MPLCONFIGDIR="$state/matplotlib"
export UV_CACHE_DIR="$state/cache/uv" UV_PYTHON_INSTALL_DIR="$state/python"
export UV_PYTHON_BIN_DIR="$state/bin" UV_LINK_MODE=copy PIP_CACHE_DIR="$state/cache/pip"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PIP_REQUIRE_VIRTUALENV=1
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME" "$MPLCONFIGDIR"
if [[ -x "$PWD/.venv/bin/python" ]]; then
    export VIRTUAL_ENV="$PWD/.venv"
    export PATH="$VIRTUAL_ENV/bin:$PATH"
elif [[ ${1:-} != uv ]]; then
    echo "Create the project .venv first (see README.md)." >&2
    exit 1
fi
exec "$@"
