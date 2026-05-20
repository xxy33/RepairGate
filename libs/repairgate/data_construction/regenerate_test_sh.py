"""Regenerate tests/test.sh in every auxiliary task to use python3 + ctrf output."""

from __future__ import annotations

import argparse
from pathlib import Path

TEST_SH = """#!/bin/bash

VERIFIER_DIR="/logs/verifier"
mkdir -p "${VERIFIER_DIR}" >/dev/null 2>&1 || true
if [ ! -d "${VERIFIER_DIR}" ] || [ ! -w "${VERIFIER_DIR}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  VERIFIER_DIR="${SCRIPT_DIR}/.verifier"
  mkdir -p "${VERIFIER_DIR}"
fi

TEST_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_outputs.py"
if [ -f /tests/test_outputs.py ]; then
  TEST_SCRIPT="/tests/test_outputs.py"
fi

if [ -d /root ]; then
  cd /root || true
fi

python3 -m pytest --ctrf "${VERIFIER_DIR}/ctrf.json" "${TEST_SCRIPT}" -rA -v
PYTEST_EXIT_CODE=$?

if [ $PYTEST_EXIT_CODE -eq 0 ]; then
  SCORE=1
  PASSED=1
  FAILED=0
  STATUS="passed"
else
  SCORE=0
  PASSED=0
  FAILED=1
  STATUS="failed"
fi

printf "%s\\n" "$SCORE" > "${VERIFIER_DIR}/reward.txt"

if [ ! -f "${VERIFIER_DIR}/ctrf.json" ]; then
  cat > "${VERIFIER_DIR}/ctrf.json" <<EOF
{"results":{"tool":{"name":"python3 -m pytest"},"summary":{"tests":1,"passed":${PASSED},"failed":${FAILED},"skipped":0,"pending":0,"other":0},"tests":[{"name":"$(basename "${TEST_SCRIPT}")","status":"${STATUS}"}]}}
EOF
fi

exit 0
"""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path("test_tasks_auxiliary"))
    args = p.parse_args(argv)
    n = 0
    for task_toml in args.root.rglob("task.toml"):
        sh = task_toml.parent / "tests" / "test.sh"
        sh.parent.mkdir(parents=True, exist_ok=True)
        sh.write_text(TEST_SH, encoding="utf-8")
        n += 1
    print(f"Rewrote test.sh in {n} tasks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
