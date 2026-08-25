#!/usr/bin/env python3
import ast
import sys
from pathlib import Path


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
    required = ["SKILL.md", "AGENTS.md", "agents/openai.yaml", "scripts/run_pipeline.py", "references/analysis-schema.md", "evals/manage-contract-performance-evidence-skill.eval.md"]
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        print("Missing: " + ", ".join(missing), file=sys.stderr)
        return 2
    for path in (root / "scripts").glob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    if "TODO" in skill or "## Gotchas" not in skill:
        print("SKILL.md contains TODO or lacks Gotchas", file=sys.stderr)
        return 2
    print("PIPELINE OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
