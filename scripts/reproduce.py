"""Recompute the complete study, including figures and the two German reports."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# One thread keeps the floating-point results identical between runs.
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")

for name in ["scenario", "hosting", "faults", "design", "annual", "figures", "report"]:
    print(f"scripts/{name}.py", flush=True)
    subprocess.run([sys.executable, "-B", f"scripts/{name}.py"], cwd=ROOT, env=ENV, check=True)
