#!/usr/bin/env python3
"""Convenience entry point: `python3 main.py <command>` is `python3 goosegaggle.py <command>`.

The tool itself lives in goosegaggle.py; this file only exists so a runner that
looks for a conventional `main.py` finds the same program.
"""

import sys

from goosegaggle import main

if __name__ == "__main__":
    sys.exit(main())
