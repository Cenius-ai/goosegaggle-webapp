#!/usr/bin/env bash
# GooseGaggle setup.
#
# GooseGaggle is a single standard-library Python file, so there is nothing to
# install from a package index.  This script verifies the interpreter, proves the
# tool imports cleanly, and exits - it never starts anything long-running and
# never asks a question.
#
# Prerequisites (installed by you, not by this script): Python 3.9 or newer.
set -euo pipefail
cd "$(dirname "$0")"

PY=${PYTHON:-python3}

"$PY" - <<'PY_CHECK'
import sys

if sys.version_info < (3, 9):
    sys.exit("GooseGaggle needs Python 3.9 or newer; found {}".format(sys.version.split()[0]))
print("python {} - ok".format(sys.version.split()[0]))
PY_CHECK

"$PY" -c 'import goosegaggle; print("goosegaggle {} imports cleanly".format(goosegaggle.VERSION))'
"$PY" goosegaggle.py --version

echo "Setup complete - no dependencies to install."
echo "Try:  python3 goosegaggle.py hens add Henrietta"
echo "Demo: bash demo.sh"
