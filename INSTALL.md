# Installing GooseGaggle

GooseGaggle is one standard-library Python file. There is no package index
involved, no database to provision and no service to configure, so installation
is a version check plus proof that the tool imports.

## Prerequisites

| Requirement | Version | Notes |
| --- | --- | --- |
| Python | 3.9 or newer | `python3 --version`. 3.11 is what this build is tested on. |
| A terminal | any | Bash is needed only for `install.sh` and `demo.sh`; the tool itself is plain Python. |

Nothing else is required: no `pip install`, no compiler, no system libraries, no
network access.

## Steps

1. **Run setup** (installs nothing, checks the interpreter, exits):

   ```bash
   bash install.sh
   ```

   Expected output ends with `Setup complete - no dependencies to install.`

2. **Confirm the tool runs**:

   ```bash
   python3 goosegaggle.py --version      # GooseGaggle 1.0.0
   python3 goosegaggle.py --help
   ```

3. **Play the demo** (uses a throwaway state file, leaves your own flock alone):

   ```bash
   bash demo.sh
   ```

4. **Run it for real** - there is no daemon and no port; the tool is the command:

   ```bash
   python3 goosegaggle.py hens add Henrietta
   python3 goosegaggle.py tally Henrietta
   python3 goosegaggle.py hens list
   ```

   State is written to `~/.goosegaggle/state.json` (created on first write) or to
   `$GOOSEGAGGLE_STATE` if you set it. `.env.example` documents that single
   variable; the tool reads it from the environment directly, so copying
   `.env.example` to `.env` is optional and changes nothing until you export it.

5. **Run the test suite**:

   ```bash
   python3 -m unittest discover -s tests
   ```

## Uninstalling

Delete `goosegaggle.py`, `main.py` and `~/.goosegaggle/` (the last one only if
you want the flock data gone too).
