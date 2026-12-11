# Using GooseGaggle

Three things, in the order a keeper does them during a day: keep the roster, log
the eggs, mark a pause, and every week or so read the feed-conversion report.

Set `GOOSEGAGGLE_STATE` to try any of this without touching your real flock:

```bash
export GOOSEGAGGLE_STATE=/tmp/goosegaggle-try.json
```

## 1. Roster and daily tallies

```bash
$ python3 goosegaggle.py hens add Henrietta
Added Henrietta
$ python3 goosegaggle.py hens add Marshmallow
Added Marshmallow
$ python3 goosegaggle.py hens list
FLOCK · last 7 days 2024-03-05 → 2024-03-11
─────────────────────────────────────────────
HEN          EGGS  STATUS
Henrietta       0  ok
Marshmallow     0  ok
─────────────────────────────────────────────
2 hens · 0 eggs in the last 7 days
```

Names are unique ignoring case, so a second `hens add henrietta` exits 2 and
changes nothing. A blank name or one longer than 40 characters is rejected the
same way:

```bash
$ python3 goosegaggle.py hens add "  "
error: hen name cannot be blank
$ echo $?
2
```

Logging eggs takes one command per nest-box visit. `--eggs` defaults to `1` and
`--date` to today, and every call appends its own ledger entry, so two visits in
a day add up:

```bash
$ python3 goosegaggle.py tally Henrietta
Henrietta: 1 egg on 2024-03-11
$ python3 goosegaggle.py tally Henrietta --eggs 2
Henrietta: 2 eggs on 2024-03-11
$ python3 goosegaggle.py tally Marshmallow --eggs 3 --date 2024-03-08
Marshmallow: 3 eggs on 2024-03-08
$ python3 goosegaggle.py hens list
```

The roster counts tallies from today plus the six prior days, so a tally from ten
days ago stays in the ledger but drops out of the seven-day column. An unknown
hen is caught before anything is written and names the fix:

```bash
$ python3 goosegaggle.py tally Bluebell
error: no hen named Bluebell, add her with: hens add Bluebell
```

Eggs below 1, a non-integer egg count or an unparseable date all exit 2 with the
state untouched:

```bash
$ python3 goosegaggle.py tally Henrietta --eggs 0
error: eggs must be a whole number of at least 1, got '0'
$ python3 goosegaggle.py tally Henrietta --date 2024-13-40
error: date must be a valid YYYY-MM-DD date, got '2024-13-40'
```

## 2. Molting and brood pauses

A pause is an annotation on the hen, not a correction of her history: flags never
delete, zero or hide a recorded tally.

```bash
$ python3 goosegaggle.py flag Marshmallow --brood on --start 2024-03-07
Marshmallow: brood from 2024-03-07, paused
$ python3 goosegaggle.py flag Pip --molt on
Pip: molt on, paused
$ python3 goosegaggle.py flag Pip --molt off
Pip: molt off, ok
```

`--start` is optional. Turning a flag on without it leaves the start date empty
(`Marshmallow: brood on, paused`); turning a flag off clears its start date.
Both flags can move in one call:

```bash
$ python3 goosegaggle.py flag Henrietta --brood off --molt on
Henrietta: molt on, paused
```

Errors - an unknown hen, a bad date, `--start` with no flag turned on, or no flag
switch at all - exit 2 and leave the flags exactly as they were:

```bash
$ python3 goosegaggle.py flag Henrietta
error: give at least one pause flag: --molt on|off --brood on|off [--start YYYY-MM-DD]
```

## 3. The weekly feed-conversion report

`week` reports one Monday-to-Sunday window. Give the week start positionally or
with `--week`; any mid-week date normalises to its Monday, so all three of these
print the same report:

```bash
python3 goosegaggle.py week 2024-03-04
python3 goosegaggle.py week --week 2024-03-04
python3 goosegaggle.py week 2024-03-06
```

Record the week's feed total with `--feed-grams` (last write for a week wins):

```bash
$ python3 goosegaggle.py week 2024-03-04 --feed-grams 1400
WEEK 2024-03-04 → 2024-03-10
──────────────────────────────────────────────
HEN          EGGS  EGGS/100G  STATUS
Henrietta       6       2.14  ok
Gertrude        5       1.79  ok
Marshmallow     4       1.43  brood from 2024-03-07, paused
Pip             3       1.07  ok
Speckle         2       0.71  ok
──────────────────────────────────────────────
FLOCK          20       1.43
feed 1400 g recorded for this week - 280 g per hen
```

How the numbers work:

* The **flock** ratio is the week's eggs divided by the week's feed, times 100.
* One feed total is logged per week, so a **hen's** share of it is the flock's
  average share (feed ÷ number of hens in the roster). That is why the per-hen
  ratios average back to the flock figure. With a single hen the two agree.
* Paused hens keep their eggs in every total and are marked `paused`, because a
  brood pause is exactly the case where a keeper wants the evidence.

A week with eggs but no feed (or `--feed-grams 0`) never divides by zero: the
report prints the totals and one explicit line, and exits 0.

```bash
$ python3 goosegaggle.py week 2024-03-11
...
FLOCK           2          -
no feed logged - conversion unavailable
$ echo $?
0
```

A week with nothing recorded says so, twice:

```bash
$ python3 goosegaggle.py week 2024-03-18
...
FLOCK           0          -
no eggs recorded for the week
no feed logged - conversion unavailable
```

Giving both week forms with dates in different weeks, or a date that is not a
valid ISO date, exits 2 without printing a report:

```bash
$ python3 goosegaggle.py week 2024-03-04 --week 2024-04-01
error: the positional week start 2024-03-04 and --week 2024-04-01 fall in different weeks; give only one of them
$ python3 goosegaggle.py week not-a-date
error: week start must be a valid YYYY-MM-DD date, got 'not-a-date'
```

## 4. When the state file is damaged

The tool fails closed and loudly, names the file and the parse error, prints no
traceback, exits 2 and leaves the file exactly as it was, so nothing is lost:

```bash
$ printf '{oops' > /tmp/goosegaggle-try.json
$ GOOSEGAGGLE_STATE=/tmp/goosegaggle-try.json python3 goosegaggle.py hens list
error: state file /tmp/goosegaggle-try.json is not valid JSON (Expecting property name enclosed in double quotes at line 1, column 2); repair or remove the file and try again
$ echo $?
2
```
