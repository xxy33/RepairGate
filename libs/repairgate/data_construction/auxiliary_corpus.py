"""Phase 1: Generate the 32-task auxiliary corpus via Sonnet 4.6.

Task seeds for the 4 families (8 tasks each) are hand-curated to exercise
the three canonical drift mechanisms (D1 format-substring, D2 calc-engine,
D3 logic-specialization) plus enough variety for ABSTAIN supervision.

For each seed, Sonnet 4.6 is prompted to emit:
    - instruction.md         (natural-language task description)
    - pytest test file       (the SkillFlow-style binary verifier)
    - sample_data files      (input files referenced by instruction)

The generator is deterministic for a fixed seed list + model version;
re-running it overwrites existing artifacts only on --force.

Usage:
    python -m libs.repairgate.data_construction.auxiliary_corpus \
        --out test_tasks_auxiliary --model claude-sonnet-4-6

The script does NOT auto-run the API. Set ANTHROPIC_API_KEY in the env
and pass --confirm to actually issue calls.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from libs.repairgate.data_construction.schema import AuxiliaryTask


# ---------------------------------------------------------------------------
# Task seeds (hand-curated, 4 families x 8 tasks).
# Each seed exercises a known drift-prone pattern; family/index/title only --
# the actual content is produced by Sonnet 4.6.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TaskSeed:
    family: str
    task_id: str
    title: str
    drift_hint: str          # which drift mechanism this seed exercises
    sample_data_spec: str    # short spec for input files


_SEEDS: list[TaskSeed] = [
    # ============== tabular-cleaning (D1 format-substring) ==============
    TaskSeed("tabular-cleaning", "01-csv-margin-format",
             "Profit-margin CSV normalization with currency formatting",
             "D1", "CSV with mixed currency formats and negative margins"),
    TaskSeed("tabular-cleaning", "02-excel-dedup-merge",
             "Excel deduplication across two snapshots",
             "D2", "two-sheet xlsx with overlapping rows"),
    TaskSeed("tabular-cleaning", "03-csv-unit-conv",
             "Lab-result unit conversion (mg/dL vs mmol/L)",
             "D3", "patient CSV with mixed-unit reference ranges"),
    TaskSeed("tabular-cleaning", "04-xlsx-pivot-rollup",
             "Quarterly pivot rollup with subtotal rows",
             "D2", "xlsx workbook with hidden subtotal rows"),
    TaskSeed("tabular-cleaning", "05-csv-encoding-clean",
             "UTF-8 BOM handling and column-name normalization",
             "edge", "CSV with mixed encoding and whitespace headers"),
    TaskSeed("tabular-cleaning", "06-multi-header-flatten",
             "Multi-level header flattening into a tidy table",
             "D3", "xlsx with 2-row header"),
    TaskSeed("tabular-cleaning", "07-numeric-text-mixed",
             "Numeric/text mixed-column type coercion",
             "D1", "CSV with text-quoted numbers"),
    TaskSeed("tabular-cleaning", "08-csv-foreign-key-check",
             "Cross-file foreign key validation",
             "mixed", "two CSVs with FK relation"),

    # ============== document-transformation (D1 format-substring) ==============
    TaskSeed("document-transformation", "01-pdf-table-extract",
             "Extract a structured table from a PDF snapshot",
             "D1", "single-page PDF with one table"),
    TaskSeed("document-transformation", "02-docx-merge-fields",
             "Merge mail-merge fields from CSV into a docx template",
             "D2", "template.docx + names.csv"),
    TaskSeed("document-transformation", "03-pdf-form-fill",
             "Programmatically fill a PDF form",
             "D2", "blank PDF form + values.json"),
    TaskSeed("document-transformation", "04-html-to-md",
             "Convert HTML report to clean Markdown preserving tables",
             "D3", "report.html with nested tables"),
    TaskSeed("document-transformation", "05-pptx-slide-extract",
             "Extract slide titles and bullet points to JSON",
             "edge", "deck.pptx with 5 slides"),
    TaskSeed("document-transformation", "06-pdf-redact-spans",
             "Redact specified text spans in a PDF",
             "D1", "PDF + redaction spec"),
    TaskSeed("document-transformation", "07-docx-toc-build",
             "Build a table of contents from heading styles",
             "D3", "docx with H1/H2 styles"),
    TaskSeed("document-transformation", "08-md-link-validate",
             "Validate internal markdown links across multiple files",
             "mixed", "directory of .md files"),

    # ============== stateful-operations (D3 logic-specialization) ==============
    TaskSeed("stateful-operations", "01-inventory-replenish",
             "Compute weekly replenishment quantities from sales + on-hand",
             "D3", "sales.csv + inventory.csv"),
    TaskSeed("stateful-operations", "02-workshop-schedule",
             "Schedule machine workshops respecting capacity constraints",
             "D2", "jobs.csv + machines.csv"),
    TaskSeed("stateful-operations", "03-route-optimization",
             "Pick shortest delivery route given pickup ordering",
             "D3", "addresses.csv + distance matrix"),
    TaskSeed("stateful-operations", "04-batch-job-retry",
             "Replay failed batch jobs with backoff and idempotency",
             "edge", "job_log.jsonl"),
    TaskSeed("stateful-operations", "05-state-machine-validate",
             "Validate a state-machine transition log",
             "D3", "states.yaml + transitions.csv"),
    TaskSeed("stateful-operations", "06-cycle-count-audit",
             "Cycle-count variance audit with threshold flagging",
             "D2", "counted.csv + book.csv"),
    TaskSeed("stateful-operations", "07-permission-diff",
             "Detect access-permission drift between two snapshots",
             "D1", "perms_before.json + perms_after.json"),
    TaskSeed("stateful-operations", "08-shift-handoff-merge",
             "Merge shift-handoff notes from multiple operators",
             "mixed", "shift_notes/ directory"),

    # ============== synthetic-finance (D1 format-substring + D2 calc) ==============
    TaskSeed("synthetic-finance", "01-bond-yield-calc",
             "Compute yield-to-maturity for a portfolio",
             "D2", "bonds.csv with face value, coupon, price"),
    TaskSeed("synthetic-finance", "02-fx-pnl-aggregate",
             "Aggregate FX P&L across currency pairs",
             "D1", "trades.csv with mixed currency formatting"),
    TaskSeed("synthetic-finance", "03-margin-call-flag",
             "Flag accounts that crossed margin-call threshold",
             "D2", "positions.csv + market_data.csv"),
    TaskSeed("synthetic-finance", "04-yoy-growth-report",
             "Year-over-year growth report with quarterly drill-down",
             "D3", "revenue.xlsx with quarterly columns"),
    TaskSeed("synthetic-finance", "05-tax-bracket-apply",
             "Apply tiered tax bracket calculation to a salary list",
             "D2", "salaries.csv + brackets.json"),
    TaskSeed("synthetic-finance", "06-cashflow-projection",
             "12-month cashflow projection with seasonal adjustment",
             "D3", "historical_cashflow.csv"),
    TaskSeed("synthetic-finance", "07-expense-anomaly",
             "Detect expense-report anomalies via threshold + ratio rules",
             "edge", "expenses.csv with policy.yaml"),
    TaskSeed("synthetic-finance", "08-allocation-rebalance",
             "Rebalance portfolio allocation to target weights",
             "mixed", "holdings.csv + target_weights.yaml"),
]


_GENERATOR_SYSTEM_PROMPT = """You are an expert task author for an agentic lifelong-learning benchmark.
Your job is to author one self-contained task for a Python coding agent.

For the given task seed, output a JSON object with these keys:

{
  "instruction_md": "<full natural-language task description, includes input file paths, output format spec, and acceptance criteria>",
  "pytest_source": "<complete Python pytest file that imports pytest and verifies the agent's output strictly>",
  "sample_data": {"<filename>": "<base64-encoded file content>", ...}
}

Rules:
- The task must be solvable by a competent Python agent in under 5 minutes.
- The pytest file must terminate with exit code 0 on correct output and non-zero otherwise.
- Use absolute paths like /root/<file> in instruction.md (SkillFlow convention).
- Include at least one negative test case in pytest (rejects obvious wrong output).
- Sample data must be small (<10KB each) and base64-encoded as utf-8 strings.
- DO NOT include the reference solution; only instruction + tests + inputs.
- The task should exercise the indicated drift_hint pattern at a structural level.

Respond with the raw JSON only, no markdown fences."""


_GENERATOR_USER_TEMPLATE = """Task seed:
- family: {family}
- task_id: {task_id}
- title: {title}
- drift_hint: {drift_hint}
- sample_data_spec: {sample_data_spec}

Generate the JSON now."""


def _extract_first_json_object(text: str) -> dict[str, Any]:
    """Find and parse the first balanced JSON object in `text`.

    Sonnet sometimes prepends a brief explanation or appends commentary
    even when instructed to emit raw JSON. We scan for the first '{',
    then count braces respecting string literals, and parse the slice.
    """
    start = text.find("{")
    if start == -1:
        raise ValueError(f"No JSON object found in response: {text[:200]!r}...")
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : i + 1])
    raise ValueError(f"Unterminated JSON object: depth never returned to 0")


def generate_one_task(seed: TaskSeed, *, model: str, api_key: str) -> AuxiliaryTask:
    """Call Sonnet 4.6 to generate one task's artifacts.

    Pure I/O; the response is parsed as JSON and packed into AuxiliaryTask.
    The caller is responsible for retry/rate limiting if needed.
    """
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise RuntimeError(
            "anthropic SDK not installed; pip install anthropic"
        ) from e

    client = anthropic.Anthropic(api_key=api_key)
    user_msg = _GENERATOR_USER_TEMPLATE.format(
        family=seed.family,
        task_id=seed.task_id,
        title=seed.title,
        drift_hint=seed.drift_hint,
        sample_data_spec=seed.sample_data_spec,
    )
    resp = client.messages.create(
        model=model,
        max_tokens=16384,
        system=_GENERATOR_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    text = resp.content[0].text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.rsplit("```", 1)[0].strip()
    obj = _extract_first_json_object(text)

    return AuxiliaryTask(
        family=seed.family,
        task_id=seed.task_id,
        title=seed.title,
        instruction_md=obj["instruction_md"],
        pytest_source=obj["pytest_source"],
        sample_data=obj.get("sample_data", {}),
    )


def materialize_task(task: AuxiliaryTask, root: Path) -> Path:
    """Write one AuxiliaryTask to SkillFlow-protocol directory layout.

    Produces:
        <root>/<family>/<task_id>/instruction.md
        <root>/<family>/<task_id>/tests/test_outputs.py
        <root>/<family>/<task_id>/tests/test.sh
        <root>/<family>/<task_id>/environment/data/<filename>
        <root>/<family>/<task_id>/task.toml
    """
    task_dir = root / task.family / task.task_id
    (task_dir / "tests").mkdir(parents=True, exist_ok=True)
    (task_dir / "environment" / "data").mkdir(parents=True, exist_ok=True)

    (task_dir / "instruction.md").write_text(task.instruction_md, encoding="utf-8")
    (task_dir / "tests" / "test_outputs.py").write_text(task.pytest_source, encoding="utf-8")
    (task_dir / "tests" / "test.sh").write_text(
        "#!/usr/bin/env bash\nset -e\ncd /tests\npython3 -m pytest -q --json-ctrf=/logs/verifier/ctrf.json test_outputs.py\n",
        encoding="utf-8",
    )

    for filename, b64 in task.sample_data.items():
        target = task_dir / "environment" / "data" / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        b64_clean = "".join(b64.split())
        b64_clean += "=" * (-len(b64_clean) % 4)
        try:
            decoded = base64.b64decode(b64_clean, validate=False)
        except Exception:
            decoded = b64.encode("utf-8")
        target.write_bytes(decoded)

    (task_dir / "task.toml").write_text(
        f"""version = "1.0"

[metadata]
author_name = "RepairGate Data Construction (Sonnet 4.6 generator)"
difficulty = "{task.difficulty}"
category = "{task.family}"
tags = ["auxiliary-corpus", "{task.family}"]

[verifier]
timeout_sec = 300.0

[agent]
timeout_sec = 600.0

[environment]
build_timeout_sec = 300.0
cpus = 1
memory_mb = 2048
storage_mb = 4096
""",
        encoding="utf-8",
    )
    return task_dir


def all_seeds() -> list[TaskSeed]:
    """Return the 32 task seeds in a stable order."""
    return list(_SEEDS)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate auxiliary corpus via Sonnet 4.6.")
    p.add_argument("--out", type=Path, default=Path("test_tasks_auxiliary"))
    p.add_argument("--model", type=str, default="claude-sonnet-4-6")
    p.add_argument(
        "--confirm",
        action="store_true",
        help="Required to actually call the Anthropic API. Without it, runs dry.",
    )
    p.add_argument(
        "--family",
        type=str,
        default=None,
        help="If set, only generate tasks for this family.",
    )
    p.add_argument(
        "--limit",
        type=int,
        default=0,
        help="If >0, only generate the first N seeds (useful for smoke tests).",
    )
    p.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip seeds whose task.toml already exists (incremental re-run).",
    )
    args = p.parse_args(argv)

    seeds = all_seeds()
    if args.family:
        seeds = [s for s in seeds if s.family == args.family]
    if args.limit > 0:
        seeds = seeds[: args.limit]

    if not args.confirm:
        print(f"Dry run; would generate {len(seeds)} tasks via {args.model}:")
        for s in seeds:
            print(f"  {s.family}/{s.task_id} ({s.drift_hint}): {s.title}")
        print("\nRe-run with --confirm to issue API calls.")
        return 0

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ANTHROPIC_API_KEY not set in environment.", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    failures: list[tuple[TaskSeed, str]] = []
    for i, seed in enumerate(seeds, start=1):
        existing = args.out / seed.family / seed.task_id / "task.toml"
        if args.skip_existing and existing.exists():
            print(f"[{i}/{len(seeds)}] SKIP {seed.family}/{seed.task_id} (already exists)")
            continue
        print(f"[{i}/{len(seeds)}] generating {seed.family}/{seed.task_id} ...")
        try:
            task = generate_one_task(seed, model=args.model, api_key=api_key)
            task_dir = materialize_task(task, args.out)
            print(f"  -> {task_dir}")
        except Exception as exc:
            print(f"  FAIL: {type(exc).__name__}: {exc}")
            failures.append((seed, f"{type(exc).__name__}: {exc}"))
            continue

    if failures:
        print(f"\n{len(failures)} failures:")
        for seed, msg in failures:
            print(f"  {seed.family}/{seed.task_id}: {msg}")
        print(f"\nRe-run with --family {failures[0][0].family} to retry one family.")
    else:
        print(f"\nAll {len(seeds)} tasks generated successfully.")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(_main())
