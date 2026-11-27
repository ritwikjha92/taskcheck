from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checks import CHECKS, check_task


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="taskcheck", description="Quality gate for benchmark task folders.")
    ap.add_argument("task", nargs="+", help="task directory (or several)")
    ap.add_argument("--only", nargs="*", choices=sorted(CHECKS), help="run only these checks")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    args = ap.parse_args(argv)

    bad = False
    report = {}
    for t in args.task:
        findings = check_task(Path(t), args.only)
        report[t] = [f.to_dict() for f in findings]
        errors = [f for f in findings if f.severity == "error"]
        warns = [f for f in findings if f.severity == "warn"]
        if errors or (args.strict and warns):
            bad = True
        if not args.json:
            print(f"== {t}: {len(errors)} error(s), {len(warns)} warning(s)")
            for f in findings:
                print(f"  [{f.severity}] {f.check}: {f.message}")
    if args.json:
        json.dump(report, sys.stdout, indent=2)
        print()
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
