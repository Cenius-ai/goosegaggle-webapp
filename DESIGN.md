# GooseGaggle design direction (committed)

The surface is a terminal, so the design source of truth is the token block at
the top of `goosegaggle.py` (`ACCENT_OKLCH`, `ACCENT_HEX`, `_ACCENT_RGB`) plus the
`Palette` that renders it. Every screen consumes those tokens; nothing hardcodes
a second palette.

| Token | Value | Use |
| --- | --- | --- |
| Accent | `oklch(0.58 0.12 165)` | The one accent. Primary status only: `Added <name>`, the tally confirmation, the flag status line. |
| Accent (hex) | `#0a9068` | The same accent for any context that cannot parse oklch. |
| Accent (ANSI) | `38;2;10;144;104` (24-bit) | What `Palette.accent()` emits on a real terminal. |
| Neutral ramp | the terminal's own foreground plus bold (headings) and dim (rules, column headers) | Everything else. Nothing overrides the user's colour scheme. |
| Separators | `─` box-drawing rules, `·` as a middot, `→` for ranges | Aligned terminal columns with box-drawing chrome. Falls back to `-`, `|`, `->` when the terminal encoding cannot carry them. |
| Type | system monospace, one ramp: `bold` headings, plain rows, `dim` chrome | No second family, no font download; the terminal already is monospace. |
| Density | compact | One line per hen, one rule above and below the table, a single summary line. No blank-line padding between rows. |

## Rules that follow from the direction

* **No colour-only signal.** Pause state is always spelled out (`ok`,
  `brood from 2024-03-07`, `molt on`, `paused`); colour never carries meaning on
  its own, so the output survives pipes, `NO_COLOR=1`, `--no-color`, ASCII
  terminals and screen readers.
* **Help-first output.** `--help` on every command is a complete page: usage,
  flags with their defaults, and at least one worked example.
* **Aligned columns, greppable rows.** Columns are computed from the real data,
  so a 40-character hen name does not break the table, and mutation commands keep
  a single-line result that a script can grep.
* **One accent, one job.** The accent marks the result of a write (added,
  recorded, flagged). Reports and errors inherit the terminal palette; errors go
  to stderr uncoloured.
* **Contrast.** The accent on a dark terminal is ~4.9:1 against black and the
  neutral text keeps the terminal's own contrast, so nothing relies on the accent
  for legibility.
* **Motion.** None. A synchronous local JSON read has nothing to animate, and the
  tool respects a `prefers-reduced-motion` world by not moving at all.
