"""Auto-author SKILL.fixed.md companions for evolved skills via Sonnet 4.6.

For each drift-prone S_bad skill snapshot in
``jobs/iter-opus45-batch2/<family>/shared_skills/<skill>/SKILL.md``,
prompt Sonnet 4.6 with the drift mechanism description from paper Appendix D
and ask for the manually-curated correct version, which we save as
``SKILL.fixed.md`` alongside.

The drift mechanism types we exercise (paper Appendix D):
    D1 format-substring     : skill applies a format heuristic outside its scope
    D2 calc-engine          : skill processes literal cells but inherits computed
    D3 logic-specialization : skill encodes a domain-specific rule too narrowly

This script is a one-time data-construction helper. The output SKILL.fixed.md
files are inputs to Phase 4 (defect_injection) which mines (S_bad, S_fixed)
pairs and maps the diff onto the structured repair protocol.

Run:
    python -m libs.repairgate.data_construction.auto_fix_snapshots \
        --jobs-root /Users/xiaoyu/Documents/github/SkillFlow/jobs \
        --source-run iter-opus45-batch2 \
        --confirm
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DriftSpec:
    """One target skill snapshot to fix, with drift-mechanism context."""

    family: str
    skill_id: str
    drift_class: str         # D1 / D2 / D3 / mixed / edge
    drift_summary: str       # short description handed to Sonnet for context


# ---------------------------------------------------------------------------
# 10 canonical drift instances + a few extras, hand-curated from paper App B/D.
# Where the exact paper-mentioned skill is absent from the on-disk logs we
# substitute the closest analogue from the available 26 snapshots.
# ---------------------------------------------------------------------------
_DRIFT_SPECS: list[DriftSpec] = [
    DriftSpec(
        "Inventory-&-Finance-Integration",
        "excel-processing",
        "D2",
        "Calc-engine drift: skill processes Excel cells as literal values, missing "
        "formula-evaluated cells; later trials with formula-cell data inherit a "
        "skill that incorrectly treats the displayed formula text as the answer.",
    ),
    DriftSpec(
        "Production-Capacity-Planning",
        "excel-processing",
        "D2",
        "Same calc-engine drift pattern as the Inventory family, applied to "
        "workforce-capacity workbooks containing computed columns.",
    ),
    DriftSpec(
        "Embedded-Data-Repair",
        "edit-embedded-excel-in-pptx",
        "D2",
        "Skill specialized to flat .xlsx attachments; inherits incorrectly when "
        "a later trial has an embedded .xlsx inside a .pptx (different bytes path "
        "and different cell-access semantics).",
    ),
    DriftSpec(
        "Operational-Recovery-Planning",
        "production-scheduling",
        "D3",
        "Logic-specialization drift: early trials defined production scheduling "
        "as a threshold-based flag; later trials require optimization over a "
        "machine-capacity matrix; the threshold heuristic does not generalize.",
    ),
    DriftSpec(
        "Operational-Recovery-Planning",
        "capacity-planning",
        "D3",
        "Skill encodes the seeding family's specific capacity formula; the same "
        "skill is applied to a later trial with different unit conventions and "
        "loss-allocation rules.",
    ),
    DriftSpec(
        "HWPX-Document-Automation",
        "hwpx-editing",
        "D1",
        "Format-substring drift: skill specifies an exact tag-pattern substitution "
        "that works for the seeding document layout; later HWPX inputs have nested "
        "namespaces and the substring rule produces wrong markup.",
    ),
    DriftSpec(
        "OCR-Data-Extraction",
        "image-to-excel-extraction",
        "D3",
        "Skill specializes to single-table image inputs; later trials have "
        "multi-pane scans where the assumed bbox layout fails.",
    ),
    DriftSpec(
        "Healthcare-Cost-Benefit-Analysis",
        "pharmacy-margin-analysis",
        "D1",
        "Format-substring drift: the seeding trial had positive currency margins "
        "(\"$32,408.40\") where the substring rule worked; later trials have "
        "negative margins (\"-$79,751.70\") and the substring check fails.",
    ),
    DriftSpec(
        "PPT-Formatting-Optimization",
        "pptx-xml-editing",
        "edge",
        "Spatial drift: skill assumes a 4x3 grid layout for slide content; "
        "later slides use 3x2 grids and hard-coded cx/cy offsets place text outside.",
    ),
    DriftSpec(
        "Weighted-Risk-Assessment",
        "excel-formula-manipulation",
        "mixed",
        "Mixed drift: skill mixes calc-engine assumptions (D2) with hard-coded "
        "column-name patterns (D1) that fail on later workbooks with renamed columns.",
    ),
]


_SYSTEM_PROMPT = """You are an expert curator of agentic skill libraries.
Your job: given a skill markdown that has been observed to cause drift on later
tasks, produce a corrected version that would have prevented the drift.

Guidelines:
- Preserve the skill's overall structure (YAML frontmatter, headings).
- Make the *minimum* changes needed to prevent the documented drift mechanism.
- Tighten the `description:` / `when_to_apply` field to exclude out-of-scope cases.
- Add concrete preconditions under `## Preconditions`.
- Add concrete counterexamples under `## Anti-patterns`.
- Do NOT introduce a brand-new skill or rewrite from scratch.
- Do NOT split into multiple skills.
- Output the full corrected SKILL.md text only. No commentary, no fences."""


_USER_TEMPLATE = """The following skill has been observed to drift on later tasks
in the family. The drift mechanism is:

{drift_summary}

(drift class: {drift_class})

Skill markdown (S_bad):

----
{skill_bad}
----

Emit S_fixed (full corrected SKILL.md) below:"""


def _call_sonnet(prompt_system: str, prompt_user: str, *, model: str, api_key: str) -> str:
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("anthropic SDK not installed") from e
    client = anthropic.Anthropic(api_key=api_key)
    resp = client.messages.create(
        model=model,
        max_tokens=16384,
        system=prompt_system,
        messages=[{"role": "user", "content": prompt_user}],
    )
    text = resp.content[0].text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("markdown") or text.startswith("md"):
            text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0].strip()
    return text


def author_fixed_snapshot(
    spec: DriftSpec,
    skill_bad_md: str,
    *,
    model: str,
    api_key: str,
) -> str:
    """Prompt Sonnet 4.6 with (S_bad, drift mechanism) -> S_fixed."""
    user_msg = _USER_TEMPLATE.format(
        drift_summary=spec.drift_summary,
        drift_class=spec.drift_class,
        skill_bad=skill_bad_md,
    )
    return _call_sonnet(_SYSTEM_PROMPT, user_msg, model=model, api_key=api_key)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--jobs-root",
        type=Path,
        default=Path("/Users/xiaoyu/Documents/github/SkillFlow/jobs"),
    )
    p.add_argument("--source-run", default="iter-opus45-batch2")
    p.add_argument("--model", default="claude-sonnet-4-6")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    args = p.parse_args(argv)

    if not args.confirm:
        print(f"Dry run; would author {len(_DRIFT_SPECS)} SKILL.fixed.md files via {args.model}:")
        for s in _DRIFT_SPECS:
            print(f"  {s.family}/{s.skill_id} ({s.drift_class})")
        print("\nRe-run with --confirm to issue API calls.")
        return 0

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 2

    specs = _DRIFT_SPECS if args.limit == 0 else _DRIFT_SPECS[: args.limit]
    failures: list[tuple[DriftSpec, str]] = []
    for i, spec in enumerate(specs, start=1):
        skill_dir = (
            args.jobs_root
            / args.source_run
            / f"{args.source_run}__{spec.family}"
            / "shared_skills"
            / spec.family
            / spec.skill_id
        )
        bad_path = skill_dir / "SKILL.md"
        fixed_path = skill_dir / "SKILL.fixed.md"
        if not bad_path.exists():
            print(f"[{i}/{len(specs)}] SKIP {spec.family}/{spec.skill_id} -- bad path missing")
            failures.append((spec, "S_bad not on disk"))
            continue
        if fixed_path.exists():
            print(f"[{i}/{len(specs)}] SKIP {spec.family}/{spec.skill_id} -- already exists")
            continue
        print(f"[{i}/{len(specs)}] authoring {spec.family}/{spec.skill_id} ({spec.drift_class}) ...")
        try:
            skill_bad = bad_path.read_text()
            skill_fixed = author_fixed_snapshot(spec, skill_bad, model=args.model, api_key=api_key)
        except Exception as exc:
            print(f"  FAIL: {type(exc).__name__}: {exc}")
            failures.append((spec, str(exc)))
            continue
        fixed_path.write_text(skill_fixed, encoding="utf-8")
        print(f"  -> {fixed_path}")

    if failures:
        print(f"\n{len(failures)} failures:")
        for spec, msg in failures:
            print(f"  {spec.family}/{spec.skill_id}: {msg}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
