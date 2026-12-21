"""Checks the workflows in .github/workflows/ with actionlint, the version pinned in ci/requirements.txt.

Validate never runs the workflows it checks, so a workflow file GitHub refuses when it starts would be found only by its
first run on main, as .github/workflows/pins.yml was (#95). actionlint reads what GitHub reads before a job starts: the
keys, the expressions and the contexts each place allows, the jobs a job needs, the ids of the steps, the cron.

The package installs the binary in the scripts folder of the Python that installed it, which is not always on the PATH (on
Windows, often not): it is found through the package's own list of files. shellcheck and pyflakes, which actionlint runs
on the run: scripts when it finds them, are turned off: the runner has shellcheck and Windows does not, and the verdict
is the same in make lint and in Validate.
"""

import subprocess
import sys
from importlib.metadata import files


def binary():
    for file in files('actionlint-py') or []:
        if file.stem == 'actionlint' and file.parent.name in ('bin', 'Scripts'):
            return str(file.locate())
    sys.exit('actionlint is not installed: run make setup (or .\\make.ps1 setup), which installs ci/requirements.txt.')


if __name__ == '__main__':
    command = [binary(), '-shellcheck=', '-pyflakes=']
    sys.exit(subprocess.run(command, check=False).returncode)  # noqa: S603 -- the package's own binary, with fixed arguments
