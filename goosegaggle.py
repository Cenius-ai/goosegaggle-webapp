#!/usr/bin/env python3
"""GooseGaggle - a one-file egg ledger for a backyard poultry flock.

Commands
    hens add <name>    register a hen (1-40 characters, unique in the flock)
    hens list          trailing 7-day egg count and pause status for every hen
    tally <hen>        add eggs for one hen (defaults: 1 egg, today)
    flag <hen>         turn the molt / brood pause flags on or off
    week [start]       weekly per-hen and flock feed-conversion report

State lives in one JSON document, GOOSEGAGGLE_STATE or
~/.goosegaggle/state.json, and is written atomically (temp file plus
os.replace) so an interrupted run never leaves a half-written flock.

Exit 0 on success, 2 on a user or validation error, with a one-line message on
stderr and no traceback.  Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Sequence

VERSION = "1.0.0"
PROG = "goosegaggle"
STATE_ENV_VAR = "GOOSEGAGGLE_STATE"
DEFAULT_STATE_FILE = "~/.goosegaggle/state.json"
STATE_VERSION = 1
MAX_HEN_NAME = 40
ROSTER_WINDOW_DAYS = 7
WEEK_DAYS = 7
FLAGS = ("brood", "molt")

# --------------------------------------------------------------------------
# Design tokens - committed direction: calm-precise, terminal dark, monospace.
# One accent: oklch(0.58 0.12 165); #0a9068 is the same accent in hex for any
# context that cannot parse oklch().  Everything else is the terminal's own
# neutral ramp, so the only colour on screen marks primary status and never
# carries a signal on its own (paused / ok are always spelled out).
# --------------------------------------------------------------------------
ACCENT_OKLCH = "oklch(0.58 0.12 165)"
ACCENT_HEX = "#0a9068"
_ACCENT_RGB = (10, 144, 104)


class UserError(Exception):
    """A mistake the keeper can fix: reported on stderr and mapped to exit 2."""


class Palette:
    """ANSI styling for the terminal surface; a no-op when colour is off."""

    def __init__(self, enabled: bool, unicode_ok: bool = True) -> None:
        self.enabled = enabled
        self.unicode_ok = unicode_ok

    def _style(self, sgr: str, text: str) -> str:
        if not self.enabled or not text:
            return text
        return "\x1b[{}m{}\x1b[0m".format(sgr, text)

    def accent(self, text: str) -> str:
        red, green, blue = _ACCENT_RGB
        return self._style("38;2;{};{};{}".format(red, green, blue), text)

    def heading(self, text: str) -> str:
        return self._style("1", text)

    def dim(self, text: str) -> str:
        return self._style("2", text)

    @property
    def rule(self) -> str:
        return "\u2500" if self.unicode_ok else "-"

    @property
    def bullet(self) -> str:
        return "\u00b7" if self.unicode_ok else "|"

    @property
    def arrow(self) -> str:
        return "\u2192" if self.unicode_ok else "->"


def colour_enabled(stream: Any, no_color: bool) -> bool:
    """Colour only on a real terminal, never when NO_COLOR / --no-color is set."""
    if no_color or os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def unicode_supported(stream: Any) -> bool:
    """Fall back to ASCII separators when the terminal encoding cannot carry them."""
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        "\u2500\u00b7\u2192".encode(encoding, "strict")
    except (LookupError, UnicodeEncodeError, TypeError):
        return False
    return True


# --------------------------------------------------------------------------
# Small value parsing helpers
# --------------------------------------------------------------------------
def parse_iso_date(raw: str, label: str) -> date:
    text = (raw or "").strip()
    problem = "{} must be a valid YYYY-MM-DD date, got {!r}".format(label, raw)
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        raise UserError(problem)
    if not (text[0:4].isdigit() and text[5:7].isdigit() and text[8:10].isdigit()):
        raise UserError(problem)
    try:
        return date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError:
        raise UserError(problem) from None


def parse_whole_number(raw: str, label: str, minimum: int) -> int:
    text = (raw or "").strip()
    problem = "{} must be a whole number of at least {}, got {!r}".format(label, minimum, raw)
    if not text.lstrip("+-").isdigit():
        raise UserError(problem)
    value = int(text, 10)
    if value < minimum:
        raise UserError(problem)
    return value


def count_phrase(count: int, singular: str, plural_form: str | None = None) -> str:
    word = singular if count == 1 else (plural_form or singular + "s")
    return "{} {}".format(count, word)


def week_start_for(day: date) -> date:
    """The Monday of the ISO week that contains `day`."""
    return day - timedelta(days=day.weekday())


# --------------------------------------------------------------------------
# State file
# --------------------------------------------------------------------------
def state_file_path() -> Path:
    raw = os.environ.get(STATE_ENV_VAR, "").strip()
    return Path(raw).expanduser() if raw else Path(DEFAULT_STATE_FILE).expanduser()


def empty_state() -> dict:
    return {"version": STATE_VERSION, "hens": [], "tallies": [], "feeds": []}


def _as_text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _is_iso_date_text(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 10 and value[4] == "-" and value[7] == "-"


def _normalise_hen(raw: Any, path: Path, index: int) -> dict:
    where = "state file {} is malformed: hens[{}]".format(path, index)
    if not isinstance(raw, dict):
        raise UserError("{} must be an object".format(where))
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise UserError("{} needs a non-blank 'name'".format(where))
    return {
        "name": name.strip(),
        "created_on": _as_text(raw.get("created_on")),
        "brood": bool(raw.get("brood", False)),
        "brood_start": _as_text(raw.get("brood_start")) or None,
        "molt": bool(raw.get("molt", False)),
        "molt_start": _as_text(raw.get("molt_start")) or None,
    }


def _normalise_tally(raw: Any, path: Path, index: int) -> dict:
    where = "state file {} is malformed: tallies[{}]".format(path, index)
    if not isinstance(raw, dict):
        raise UserError("{} must be an object".format(where))
    hen_name = raw.get("hen_name")
    if not isinstance(hen_name, str) or not hen_name.strip():
        raise UserError("{} needs a non-blank 'hen_name'".format(where))
    if not _is_iso_date_text(raw.get("date")):
        raise UserError("{} needs an ISO YYYY-MM-DD 'date'".format(where))
    eggs = raw.get("eggs")
    if isinstance(eggs, bool) or not isinstance(eggs, int) or eggs < 1:
        raise UserError("{} needs a whole-number 'eggs' of at least 1".format(where))
    return {
        "hen_name": hen_name.strip(),
        "date": raw["date"],
        "eggs": eggs,
        "logged_at": _as_text(raw.get("logged_at")),
    }


def _normalise_feed(raw: Any, path: Path, index: int) -> dict:
    where = "state file {} is malformed: feeds[{}]".format(path, index)
    if not isinstance(raw, dict):
        raise UserError("{} must be an object".format(where))
    if not _is_iso_date_text(raw.get("week_start")):
        raise UserError("{} needs an ISO YYYY-MM-DD 'week_start'".format(where))
    grams = raw.get("grams")
    if isinstance(grams, bool) or not isinstance(grams, int) or grams < 0:
        raise UserError("{} needs a whole-number 'grams' of at least 0".format(where))
    return {
        "week_start": raw["week_start"],
        "grams": grams,
        "logged_at": _as_text(raw.get("logged_at")),
    }


def normalise_state(data: Any, path: Path) -> dict:
    """Validate the on-disk document, so a broken file fails loudly and safely."""
    if not isinstance(data, dict):
        raise UserError(
            "state file {} is malformed: expected a JSON object at the top level".format(path)
        )
    state = empty_state()
    builders = {"hens": _normalise_hen, "tallies": _normalise_tally, "feeds": _normalise_feed}
    for key, builder in builders.items():
        value = data.get(key)
        if value is None:
            value = []
        if not isinstance(value, list):
            raise UserError("state file {} is malformed: '{}' must be a list".format(path, key))
        state[key] = [builder(item, path, index) for index, item in enumerate(value)]
    return state


class StateStore:
    """Loads and atomically saves the flock document."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict:
        if not self.path.exists():
            return empty_state()
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return empty_state()
        except OSError as exc:
            raise UserError(
                "cannot read state file {}: {}".format(self.path, exc.strerror or exc)
            ) from None
        if not raw.strip():
            return empty_state()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise UserError(
                "state file {} is not valid JSON ({} at line {}, column {}); "
                "repair or remove the file and try again".format(
                    self.path, exc.msg, exc.lineno, exc.colno
                )
            ) from None
        return normalise_state(data, self.path)

    def save(self, state: dict) -> None:
        payload = json.dumps(state, indent=2) + "\n"
        tmp_path = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            handle_fd, tmp_name = tempfile.mkstemp(
                dir=str(self.path.parent), prefix=self.path.name + ".", suffix=".tmp"
            )
            tmp_path = Path(tmp_name)
            with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.path)
            tmp_path = None
        except OSError as exc:
            raise UserError(
                "cannot write state file {}: {}".format(self.path, exc.strerror or exc)
            ) from None
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink()
                except OSError:
                    # Best effort: the write failure above is already reported.
                    pass


# --------------------------------------------------------------------------
# Flock queries
# --------------------------------------------------------------------------
def find_hen(state: dict, name: str):
    needle = (name or "").strip().casefold()
    if not needle:
        return None
    for hen in state["hens"]:
        if hen["name"].casefold() == needle:
            return hen
    return None


def is_paused(hen: dict) -> bool:
    return any(hen.get(flag) for flag in FLAGS)


def status_parts(hen: dict, include_off: Iterable[str] = ()) -> list:
    parts = []
    for flag in FLAGS:
        if hen.get(flag):
            start = hen.get("{}_start".format(flag))
            parts.append("{} from {}".format(flag, start) if start else "{} on".format(flag))
    for flag in include_off:
        if not hen.get(flag):
            parts.append("{} off".format(flag))
    return parts


def status_text(hen: dict, include_off: Iterable[str] = ()) -> str:
    parts = status_parts(hen, include_off)
    parts.append("paused" if is_paused(hen) else "ok")
    return ", ".join(parts)


def eggs_by_hen(state: dict, start: date, end: date) -> dict:
    """Egg totals keyed by case-folded hen name for tallies inside [start, end]."""
    start_text, end_text = start.isoformat(), end.isoformat()
    totals = {}
    for tally in state["tallies"]:
        # ISO dates compare correctly as text, so no per-tally date parsing here.
        if not (start_text <= tally["date"] <= end_text):
            continue
        key = tally["hen_name"].casefold()
        totals[key] = totals.get(key, 0) + tally["eggs"]
    return totals


def feed_for_week(state: dict, week_start: date):
    key = week_start.isoformat()
    grams = None
    for feed in state["feeds"]:
        if feed["week_start"] == key:
            grams = feed["grams"]  # last write wins
    return grams


def record_feed(state: dict, week_start: date, grams: int) -> None:
    key = week_start.isoformat()
    stamp = datetime.now().isoformat(timespec="seconds")
    for feed in state["feeds"]:
        if feed["week_start"] == key:
            feed["grams"] = grams
            feed["logged_at"] = stamp
            return
    state["feeds"].append({"week_start": key, "grams": grams, "logged_at": stamp})


def conversion_text(eggs: int, grams) -> str:
    """Eggs per 100 g of feed, or a dash when the ratio is undefined."""
    if not grams:
        return "-"
    return "{:.2f}".format(eggs / grams * 100)


# --------------------------------------------------------------------------
# Report rendering
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class RosterRow:
    name: str
    eggs: int
    status: str


def render_roster(rows: Sequence[RosterRow], today: date, total_eggs: int, palette: Palette) -> list:
    window_start = today - timedelta(days=ROSTER_WINDOW_DAYS - 1)
    name_width = max([len("HEN")] + [len(row.name) for row in rows])
    header = "{}  {}  {}".format("HEN".ljust(name_width), "EGGS".rjust(4), "STATUS")
    rule = palette.rule * len(header)
    title = "FLOCK {} last {} days {} {} {}".format(
        palette.bullet,
        ROSTER_WINDOW_DAYS,
        window_start.isoformat(),
        palette.arrow,
        today.isoformat(),
    )
    lines = [palette.heading(title), palette.dim(rule), palette.dim(header)]
    for row in rows:
        lines.append("{}  {:>4}  {}".format(row.name.ljust(name_width), row.eggs, row.status))
    lines.append(palette.dim(rule))
    lines.append(
        "{} {} {} in the last {} days".format(
            count_phrase(len(rows), "hen"),
            palette.bullet,
            count_phrase(total_eggs, "egg"),
            ROSTER_WINDOW_DAYS,
        )
    )
    return lines


def render_week(state: dict, week_start: date, palette: Palette) -> list:
    week_end = week_start + timedelta(days=WEEK_DAYS - 1)
    totals = eggs_by_hen(state, week_start, week_end)
    feed_grams = feed_for_week(state, week_start)
    hens = state["hens"]
    hen_eggs = [(hen, totals.get(hen["name"].casefold(), 0)) for hen in hens]
    flock_total = sum(eggs for _, eggs in hen_eggs)
    statuses = [status_text(hen) for hen, _ in hen_eggs]
    # One feed total is logged per week, so a hen's share is the flock's average
    # share: the week's grams divided evenly between the hens in the roster.
    hen_share = feed_grams / len(hens) if (feed_grams and hens) else None
    conversions = [conversion_text(eggs, hen_share) for _, eggs in hen_eggs]
    flock_conversion = conversion_text(flock_total, feed_grams)

    name_width = max([len("HEN")] + [len(hen["name"]) for hen in hens])
    eggs_width = max([len("EGGS"), len(str(flock_total))] + [len(str(eggs)) for _, eggs in hen_eggs])
    conv_width = max([len("EGGS/100G"), len(flock_conversion)] + [len(item) for item in conversions])
    header = "{}  {}  {}  STATUS".format(
        "HEN".ljust(name_width), "EGGS".rjust(eggs_width), "EGGS/100G".rjust(conv_width)
    )
    rule = palette.rule * len(header)
    title = "WEEK {} {} {}".format(week_start.isoformat(), palette.arrow, week_end.isoformat())

    lines = [palette.heading(title), palette.dim(rule), palette.dim(header)]
    for (hen, eggs), status, conversion in zip(hen_eggs, statuses, conversions):
        lines.append(
            "{}  {:>{}}  {:>{}}  {}".format(
                hen["name"].ljust(name_width), eggs, eggs_width, conversion, conv_width, status
            )
        )
    lines.append(palette.dim(rule))
    lines.append(
        "{}  {:>{}}  {:>{}}".format(
            "FLOCK".ljust(name_width), flock_total, eggs_width, flock_conversion, conv_width
        ).rstrip()
    )
    if flock_total == 0:
        lines.append("no eggs recorded for the week")
    if feed_grams:
        lines.append(
            "feed {} g recorded for this week - {} g per hen".format(
                feed_grams, "{:.0f}".format(hen_share) if hen_share else "0"
            )
        )
    else:
        lines.append("no feed logged - conversion unavailable")
    return lines


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------
def cmd_hens_add(args: argparse.Namespace, store: StateStore, palette: Palette) -> int:
    name = (args.name or "").strip()
    if not name:
        raise UserError("hen name cannot be blank")
    if len(name) > MAX_HEN_NAME:
        raise UserError(
            "hen name cannot be longer than {} characters, got {}".format(MAX_HEN_NAME, len(name))
        )
    state = store.load()
    existing = find_hen(state, name)
    if existing is not None:
        raise UserError("a hen named {} is already in the flock".format(existing["name"]))
    state["hens"].append(
        {
            "name": name,
            "created_on": date.today().isoformat(),
            "brood": False,
            "brood_start": None,
            "molt": False,
            "molt_start": None,
        }
    )
    store.save(state)
    print(palette.accent("Added {}".format(name)))
    return 0


def cmd_hens_list(args: argparse.Namespace, store: StateStore, palette: Palette) -> int:
    state = store.load()
    if not state["hens"]:
        print("No hens yet. Add one with: hens add <name>")
        return 0
    today = date.today()
    window_start = today - timedelta(days=ROSTER_WINDOW_DAYS - 1)
    totals = eggs_by_hen(state, window_start, today)
    rows = [
        RosterRow(hen["name"], totals.get(hen["name"].casefold(), 0), status_text(hen))
        for hen in state["hens"]
    ]
    print("\n".join(render_roster(rows, today, sum(row.eggs for row in rows), palette)))
    return 0


def cmd_tally(args: argparse.Namespace, store: StateStore, palette: Palette) -> int:
    hen_label = (args.hen or "").strip()
    state = store.load()
    hen = find_hen(state, hen_label)
    if hen is None:
        raise UserError("no hen named {}, add her with: hens add {}".format(hen_label, hen_label))
    eggs = parse_whole_number(args.eggs, label="eggs", minimum=1)
    laid_on = parse_iso_date(args.date, "date") if args.date else date.today()
    state["tallies"].append(
        {
            "hen_name": hen["name"],
            "date": laid_on.isoformat(),
            "eggs": eggs,
            "logged_at": datetime.now().isoformat(timespec="seconds"),
        }
    )
    store.save(state)
    print(
        palette.accent(
            "{}: {} on {}".format(hen["name"], count_phrase(eggs, "egg"), laid_on.isoformat())
        )
    )
    return 0


def cmd_flag(args: argparse.Namespace, store: StateStore, palette: Palette) -> int:
    changes = {}
    if args.brood is not None:
        changes["brood"] = args.brood == "on"
    if args.molt is not None:
        changes["molt"] = args.molt == "on"
    if not changes:
        raise UserError(
            "give at least one pause flag: --molt on|off --brood on|off [--start YYYY-MM-DD]"
        )
    start = parse_iso_date(args.start, "--start date") if args.start else None
    turned_on = [flag for flag, enabled in changes.items() if enabled]
    if start is not None and not turned_on:
        raise UserError(
            "--start only stamps a flag turned on in the same call; add --molt on or --brood on"
        )
    hen_label = (args.hen or "").strip()
    state = store.load()
    hen = find_hen(state, hen_label)
    if hen is None:
        raise UserError("no hen named {}, add her with: hens add {}".format(hen_label, hen_label))
    for flag, enabled in changes.items():
        hen[flag] = enabled
        hen["{}_start".format(flag)] = start.isoformat() if (enabled and start) else None
    store.save(state)
    print(palette.accent("{}: {}".format(hen["name"], status_text(hen, include_off=tuple(changes)))))
    return 0


def resolve_week_start(args: argparse.Namespace) -> date:
    positional = args.week_start
    option = args.week
    if positional and option:
        first = parse_iso_date(positional, "week start")
        second = parse_iso_date(option, "--week")
        if week_start_for(first) != week_start_for(second):
            raise UserError(
                "the positional week start {} and --week {} fall in different weeks; "
                "give only one of them".format(first.isoformat(), second.isoformat())
            )
        return week_start_for(first)
    if positional or option:
        return week_start_for(parse_iso_date(positional or option, "week start"))
    return week_start_for(date.today())


def cmd_week(args: argparse.Namespace, store: StateStore, palette: Palette) -> int:
    week_start = resolve_week_start(args)
    feed_grams = (
        parse_whole_number(args.feed_grams, label="feed grams", minimum=0)
        if args.feed_grams is not None
        else None
    )
    state = store.load()
    if feed_grams is not None:
        record_feed(state, week_start, feed_grams)
        store.save(state)
    print("\n".join(render_week(state, week_start, palette)))
    return 0


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------
ROSTER_EPILOG = """\
Examples:
  {prog} hens add Henrietta
  {prog} hens list
""".format(prog=PROG)

ROOT_EPILOG = """\
commands
  hens add <name>   register a hen; the name is unique and up to 40 characters
  hens list         trailing 7-day egg count and pause status for every hen
  tally <hen>       add eggs for one hen (defaults: 1 egg, today)
  flag <hen>        turn the molt or brood pause flag on or off
  week [start]      weekly per-hen and flock feed-conversion report

examples
  {prog} hens add Henrietta
  {prog} tally Henrietta --eggs 2
  {prog} flag Henrietta --brood on --start 2024-03-04
  {prog} week 2024-03-04 --feed-grams 1400
""".format(prog=PROG)

TALLY_EPILOG = """\
Each call appends its own ledger entry, so several tallies on one day sum.

examples
  {prog} tally Henrietta
  {prog} tally Henrietta --eggs 3 --date 2024-03-05
""".format(prog=PROG)

FLAG_EPILOG = """\
A pause is an annotation on the hen, never a correction of her history: flags
never change recorded tallies.  --start stamps the flag(s) turned on in this
call; turning a flag off clears its start date.

examples
  {prog} flag Henrietta --brood on --start 2024-03-04
  {prog} flag Henrietta --molt on
  {prog} flag Henrietta --brood off --molt off
""".format(prog=PROG)

WEEK_EPILOG = """\
The week start may be given positionally or with --week; both normalise to the
Monday of that ISO week, and a mid-week date reports the week containing it.
Conversion is eggs per 100 g of feed; without a feed total for the week the
report says "no feed logged - conversion unavailable" instead of a ratio.

examples
  {prog} week 2024-03-04
  {prog} week --week 2024-03-06 --feed-grams 1400
""".format(prog=PROG)


def _colour_parent() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--no-color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="never emit ANSI colour, even on a terminal",
    )
    return parent


def _subparser(parents, name: str, help_text: str, description: str, epilog: str):
    return parents.add_parser(
        name,
        help=help_text,
        description=description,
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[_colour_parent()],
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            "Keep an egg ledger for a backyard flock: per-hen tallies, molting and brood "
            "pause flags, and a weekly feed-conversion report."
        ),
        epilog=ROOT_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[_colour_parent()],
    )
    parser.add_argument("--version", action="version", version="GooseGaggle {}".format(VERSION))
    commands = parser.add_subparsers(dest="command", metavar="command", required=True)

    hens = _subparser(
        commands, "hens", "manage the flock roster", "Register hens and list the roster.", ROSTER_EPILOG
    )
    hen_commands = hens.add_subparsers(dest="hens_command", metavar="subcommand", required=True)
    add_hen = _subparser(
        hen_commands,
        "add",
        "register a hen by name",
        "Register a hen.  Names are unique in the flock, ignoring case.",
        "",
    )
    add_hen.add_argument("name", help="hen name, 1-40 characters, unique in the flock")
    add_hen.set_defaults(handler=cmd_hens_add)
    list_hens = _subparser(
        hen_commands,
        "list",
        "show every hen with her trailing 7-day egg count",
        "Print one line per hen: eggs in the last 7 days and her pause status.",
        "",
    )
    list_hens.set_defaults(handler=cmd_hens_list)

    tally = _subparser(
        commands,
        "tally",
        "record eggs for one hen",
        "Append eggs for one hen.  Defaults are 1 egg and today's date.",
        TALLY_EPILOG,
    )
    tally.add_argument("hen", help="name of a hen already in the flock")
    tally.add_argument(
        "--eggs",
        default="1",
        metavar="N",
        help="eggs to add, a whole number of at least 1 (default: 1)",
    )
    tally.add_argument(
        "--date", default=None, metavar="YYYY-MM-DD", help="day the eggs were laid (default: today)"
    )
    tally.set_defaults(handler=cmd_tally)

    flag = _subparser(
        commands,
        "flag",
        "set the molt or brood pause flag",
        "Turn the molt and brood pause flags on or off for one hen.",
        FLAG_EPILOG,
    )
    flag.add_argument("hen", help="name of a hen already in the flock")
    flag.add_argument("--molt", choices=("on", "off"), default=None, help="turn the molt pause on or off")
    flag.add_argument(
        "--brood", choices=("on", "off"), default=None, help="turn the brood pause on or off"
    )
    flag.add_argument(
        "--start",
        default=None,
        metavar="YYYY-MM-DD",
        help="start date stamped on the flag(s) turned on in this call",
    )
    flag.set_defaults(handler=cmd_flag)

    week = _subparser(
        commands,
        "week",
        "print a week's feed-conversion summary",
        "Print per-hen and flock egg totals for one Monday-to-Sunday week, with eggs per "
        "100 g of feed once that week's feed is recorded.",
        WEEK_EPILOG,
    )
    week.add_argument(
        "week_start",
        nargs="?",
        default=None,
        metavar="WEEK_START",
        help="any date in the week, usually the Monday (default: this week)",
    )
    week.add_argument(
        "--week", default=None, metavar="YYYY-MM-DD", help="the same week start, as a flag"
    )
    week.add_argument(
        "--feed-grams",
        default=None,
        metavar="N",
        help="record that week's total feed in grams (whole number, 0 or more)",
    )
    week.set_defaults(handler=cmd_week)

    return parser


def _silence_broken_pipe() -> None:
    """Point stdout at /dev/null so interpreter shutdown does not complain."""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except OSError:
        # Nothing left to protect: the reader is already gone.
        pass


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    palette = Palette(
        enabled=colour_enabled(sys.stdout, getattr(args, "no_color", False)),
        unicode_ok=unicode_supported(sys.stdout),
    )
    store = StateStore(state_file_path())
    try:
        return int(args.handler(args, store, palette))
    except UserError as error:
        print("error: {}".format(error), file=sys.stderr)
        return 2
    except BrokenPipeError:
        _silence_broken_pipe()
        return 0
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
