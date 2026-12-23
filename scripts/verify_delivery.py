"""Read-only delivery audit including unit and regression tests."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for command in [["-m", "unittest", "discover", "-s", "tests"], ["scripts/delivery_check.py"]]:
    subprocess.run([sys.executable, "-B", *command], cwd=root, check=True)
