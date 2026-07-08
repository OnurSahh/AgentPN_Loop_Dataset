#!/usr/bin/env python3
"""One command that checks everything: dataset counts, schema validity,
public-file leakage (canonical AND interactive), action-vocabulary closure,
scoring-weight sum, that both modes actually run, that example outputs
score successfully, that reports exist, and that no placeholders remain.

Usage:
    python scripts/validate_all.py
Exit code 0 if every check passes, 1 otherwise.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from agentpn_loop import validation  # noqa: E402


def main():
    report = validation.run_all()
    for msg in report.oks:
        print(f"  ok:   {msg}")
    for msg in report.errors:
        print(f"  FAIL: {msg}")
    print()
    if report.passed:
        print(f"VALIDATION PASSED: {len(report.oks)} check group(s) green")
        return 0
    print(f"VALIDATION FAILED: {len(report.errors)} error(s)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
