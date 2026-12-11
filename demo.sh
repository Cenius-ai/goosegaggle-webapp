#!/usr/bin/env bash
# GooseGaggle demo - one week in the life of a small flock, end to end.
#
# Every command below runs to completion and exits; nothing prompts, nothing
# touches the network, and the whole run works against a throwaway state file so
# your own flock is never modified.  Set KEEP_DEMO_STATE=1 to keep that file
# around afterwards and inspect it.
set -euo pipefail
cd "$(dirname "$0")"

PY=${PYTHON:-python3}
DEMO_DIR=${DEMO_DIR:-$(mktemp -d)}
export GOOSEGAGGLE_STATE="$DEMO_DIR/state.json"

cleanup() {
    if [ -z "${KEEP_DEMO_STATE:-}" ]; then
        rm -rf "$DEMO_DIR"
    fi
}
trap cleanup EXIT

# Run one command with the invocation echoed first, so the transcript reads as
# documentation as well as proof.
gg() {
    echo
    echo "\$ goosegaggle $*"
    "$PY" goosegaggle.py "$@"
}

# Run a command expected to fail, and show the exit code it produced.
gg_fail() {
    echo
    echo "\$ goosegaggle $*"
    set +e
    "$PY" goosegaggle.py "$@" 2>&1 | sed 's/^/  /'
    status=${PIPESTATUS[0]}
    set -e
    echo "  (exit $status)"
}

day_ago() {
    "$PY" -c 'import datetime, sys; print((datetime.date.today() - datetime.timedelta(days=int(sys.argv[1]))).isoformat())' "$1"
}

echo "GooseGaggle demo"
echo "state file: $GOOSEGAGGLE_STATE"
echo "================================================================"

echo
echo "# 1. A brand new flock has nothing in it yet."
gg hens list

echo
echo "# 2. Register the hens - names are unique, ignoring case."
gg hens add Henrietta
gg hens add Gertrude
gg hens add Marshmallow
gg hens add Pip
gg hens add Speckle
gg_fail hens add "  "

echo
echo "# 3. Tally the last few days. --eggs defaults to 1 and --date to today,"
echo "#    and each call appends its own ledger entry, so entries sum."
gg tally Henrietta --eggs 2
gg tally Henrietta --eggs 1 --date "$(day_ago 1)"
gg tally Gertrude --eggs 2 --date "$(day_ago 2)"
gg tally Marshmallow
gg tally Marshmallow --eggs 1 --date "$(day_ago 3)"
gg tally Pip --eggs 1 --date "$(day_ago 5)"
gg tally Speckle --eggs 2 --date "$(day_ago 1)"
gg_fail tally Bluebell --eggs 1

echo
echo "# 4. Mark the pause flags. Marshmallow is brooding, Pip is molting."
echo "#    A pause never changes a recorded tally - it only annotates the hen."
gg flag Marshmallow --brood on --start "$(day_ago 4)"
gg flag Pip --molt on --start "$(day_ago 2)"

echo
echo "# 5. The roster: eggs in the trailing seven days plus each hen's status."
gg hens list

echo
echo "# 6. Weekly feed conversion. A past week, with tallies and 1400 g of feed."
 echo "#    Pause flags describe the hen today, so a paused hen stays marked in"
 echo "#    every week's report - a brood pause is when the evidence matters most."
gg tally Henrietta --eggs 6 --date 2024-03-05
gg tally Gertrude --eggs 5 --date 2024-03-06
gg tally Marshmallow --eggs 4 --date 2024-03-07
gg tally Pip --eggs 3 --date 2024-03-09
gg tally Speckle --eggs 2 --date 2024-03-10
gg week 2024-03-04 --feed-grams 1400

echo
echo "# 7. The same report through the --week alias, and through a mid-week date:"
echo "#    both normalise to Monday 2024-03-04."
gg week --week 2024-03-07

echo
echo "# 8. A week with eggs but no feed logged reports no ratio instead of"
echo "#    dividing by zero, and the report still exits 0."
gg tally Speckle --eggs 2 --date 2024-03-12
gg week 2024-03-11

echo
echo "# 9. A week with nothing recorded at all."
gg week 2024-03-18

echo
echo "# 10. Turning a pause off clears its start date."
gg flag Pip --molt off
gg hens list

echo
echo "Demo complete. Your own flock was untouched:"
echo "  GOOSEGAGGLE_STATE=$GOOSEGAGGLE_STATE"
if [ -n "${KEEP_DEMO_STATE:-}" ]; then
    echo "  (kept: inspect it with cat \"\$GOOSEGAGGLE_STATE\")"
fi
