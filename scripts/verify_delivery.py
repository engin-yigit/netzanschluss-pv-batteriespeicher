"""Run the tests and compare the stored results with their checksums."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
INDEX = RESULTS / "delivery.json"


def checksums():
    return {
        p.relative_to(RESULTS).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(RESULTS.rglob("*"))
        if p.is_file() and p != INDEX
    }


def main():
    current = checksums()
    if sys.argv[1:] == ["--record"]:
        INDEX.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
        return
    subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT, check=True
    )
    recorded = json.loads(INDEX.read_text(encoding="utf-8"))
    changed = sorted(
        name for name in current.keys() | recorded.keys() if current.get(name) != recorded.get(name)
    )
    if changed:
        raise SystemExit("Changed result files: " + ", ".join(changed))
    print(f"{len(current)} result files match the recorded checksums")


if __name__ == "__main__":
    main()
