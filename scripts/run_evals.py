#!/usr/bin/env python3
import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if not args.validate:
        parser.error("only --validate is supported")
    root = Path(__file__).resolve().parents[1]
    spec = root / "evals" / "manage-contract-performance-evidence-skill.eval.md"
    if not spec.is_file() or "## Binary checks" not in spec.read_text(encoding="utf-8") or "split: test" not in spec.read_text(encoding="utf-8"):
        print("INVALID", file=sys.stderr)
        return 2
    result = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(root / "tests"), "-v"])
    if result.returncode:
        return result.returncode
    print("VALID")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
