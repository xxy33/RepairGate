"""Phase 4: Reconstruct (S_bad, S_fixed) pairs from historical SkillFlow drift logs.

We mine the 10 canonical binary-drift instances from the Opus 4.5 SkillFlow
iter runs (jobs/iter-opus45-*) and pair each with the manually-curated fixed
version. The diff is then mapped onto the structured repair protocol.

For each (S_bad, S_fixed) pair we produce one DefectPair with:
    drift_class    : D1 format-substring / D2 calc-engine / D3 logic-specialization
                     / mixed / edge
    skill_bad_md   : the snapshot that triggered the drift downstream
    skill_fixed_md : the corrected snapshot
    gold_edit_sequence : ACTION:/TARGET:/PATCH: text per action_space format

The 10 canonical drift instances are documented in paper Appendix B and
reconstructed by family:
    excel-processing (3 in Inventory-&-Finance-Integration)
    edit-embedded-excel-in-pptx (2 in Embedded-Data-Repair)
    production-scheduling (2 in Operational-Recovery-Planning)
    excel-word-reporting (1 in Distribution-Center-Auditing)
    hwpx-editing (1)
    image-to-excel-extraction (1)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from libs.repairgate.data_construction.schema import DefectPair


@dataclass(frozen=True)
class DriftSeed:
    drift_id: str
    drift_class: str
    family: str
    skill_id: str
    source_run: str           # e.g. "iter-opus45-batch1"
    seeding_trial: str        # trial that produced S_bad
    inheritor_trial: str = "" # trial where the drift manifested


_DRIFT_SEEDS: list[DriftSeed] = [
    # 10 canonical drift seeds aligned with auto_fix_snapshots._DRIFT_SPECS.
    DriftSeed("D2-excel-processing-inventory", "D2",
              "Inventory-&-Finance-Integration", "excel-processing",
              "iter-opus45-batch2", ""),
    DriftSeed("D2-excel-processing-production", "D2",
              "Production-Capacity-Planning", "excel-processing",
              "iter-opus45-batch2", ""),
    DriftSeed("D2-calc-engine-embedded", "D2",
              "Embedded-Data-Repair", "edit-embedded-excel-in-pptx",
              "iter-opus45-batch2", ""),
    DriftSeed("D3-production-scheduling", "D3",
              "Operational-Recovery-Planning", "production-scheduling",
              "iter-opus45-batch2", ""),
    DriftSeed("D3-capacity-planning", "D3",
              "Operational-Recovery-Planning", "capacity-planning",
              "iter-opus45-batch2", ""),
    DriftSeed("D1-hwpx-editing", "D1",
              "HWPX-Document-Automation", "hwpx-editing",
              "iter-opus45-batch2", ""),
    DriftSeed("D3-image-to-excel", "D3",
              "OCR-Data-Extraction", "image-to-excel-extraction",
              "iter-opus45-batch2", ""),
    DriftSeed("D1-pharmacy-margin", "D1",
              "Healthcare-Cost-Benefit-Analysis", "pharmacy-margin-analysis",
              "iter-opus45-batch2", ""),
    DriftSeed("edge-pptx-xml", "edge",
              "PPT-Formatting-Optimization", "pptx-xml-editing",
              "iter-opus45-batch2", ""),
    DriftSeed("mixed-excel-formula", "mixed",
              "Weighted-Risk-Assessment", "excel-formula-manipulation",
              "iter-opus45-batch2", ""),
]


def all_drift_seeds() -> list[DriftSeed]:
    """Return the 10 canonical drift seeds in a stable order."""
    return list(_DRIFT_SEEDS)


def locate_skill_snapshot(seed: DriftSeed, jobs_root: Path) -> tuple[str, str] | None:
    """Read the bad (post-seeding) and fixed (pre-seeding) skill snapshots.

    Returns (skill_bad_md, skill_fixed_md). The bad snapshot is taken from
    the family directory right after the seeding trial; the fixed snapshot
    is the manually-curated version that the repair head should produce.

    Returns None if the source directory is missing.
    """
    family_dir = jobs_root / seed.source_run / f"{seed.source_run}__{seed.family}"
    if not family_dir.exists():
        return None
    skill_dir = family_dir / "shared_skills" / seed.family / seed.skill_id
    bad_path = skill_dir / "SKILL.md"
    fixed_path = skill_dir / "SKILL.fixed.md"  # author-curated alongside
    if not bad_path.exists() or not fixed_path.exists():
        return None
    return bad_path.read_text(), fixed_path.read_text()


def diff_to_action_sequence(skill_bad: str, skill_fixed: str, drift_class: str) -> str:
    """Map (skill_bad -> skill_fixed) diff onto a structured repair sequence.

    Heuristic mapper restricted to the 5 executable labels of the v1
    applier (ADD_PRECONDITION / TIGHTEN_WHEN_TO_APPLY / ADD_COUNTEREXAMPLE /
    DELETE_CLAUSE / NOOP). SPLIT_SKILL / MERGE_SKILLS may appear as advisory
    annotations in source drift logs but are NOT emitted here.

    Mapping rules (in apply order):
        1. YAML frontmatter `description:` line changed
           -> TIGHTEN_WHEN_TO_APPLY with TARGET=description.when_to_apply
        2. New bullets under `## Preconditions`
           -> one ADD_PRECONDITION per added bullet
        3. New bullets under `## Anti-patterns`
           -> one ADD_COUNTEREXAMPLE per added bullet
        4. Removed lines (present in bad, absent in fixed, not covered above)
           -> one DELETE_CLAUSE with TARGET = the removed substring
        5. If no other action emitted, fallback to NOOP

    Each emitted action block is three lines:
        ACTION: <NAME>
        TARGET: <field-path>
        PATCH: "<text>"
    Blocks are separated by a single "---" line, matching
    action_space._ACTION_BLOCK_RE.
    """
    import re

    frontmatter_re = re.compile(r"^---\n(?P<body>.*?)\n---\n", re.DOTALL)
    desc_re = re.compile(r"^description:\s*(.*)$", re.MULTILINE)

    def split_frontmatter(md: str) -> tuple[str, str]:
        m = frontmatter_re.match(md)
        if not m:
            return "", md
        return m.group("body"), md[m.end():]

    def section_bullets(body: str, header: str) -> list[str]:
        pattern = re.compile(
            rf"{re.escape(header)}\n(?P<content>(?:[^\n]*\n)*?)(?=\n##|\Z)",
            re.MULTILINE,
        )
        m = pattern.search(body)
        if not m:
            return []
        lines = [ln.strip() for ln in m.group("content").splitlines()]
        return [ln[2:].strip() for ln in lines if ln.startswith("- ")]

    actions: list[tuple[str, str, str]] = []

    bad_fm, bad_body = split_frontmatter(skill_bad)
    fixed_fm, fixed_body = split_frontmatter(skill_fixed)

    # 1. description / when_to_apply change
    bad_desc = desc_re.search(bad_fm)
    fixed_desc = desc_re.search(fixed_fm)
    if bad_desc and fixed_desc and bad_desc.group(1).strip() != fixed_desc.group(1).strip():
        actions.append(
            ("TIGHTEN_WHEN_TO_APPLY", "description.when_to_apply", fixed_desc.group(1).strip())
        )

    # 2. Preconditions additions
    bad_pre = set(section_bullets(bad_body, "## Preconditions"))
    fixed_pre = section_bullets(fixed_body, "## Preconditions")
    for bullet in fixed_pre:
        if bullet not in bad_pre and bullet:
            actions.append(("ADD_PRECONDITION", "body.preconditions", bullet))

    # 3. Anti-patterns additions
    bad_anti = set(section_bullets(bad_body, "## Anti-patterns"))
    fixed_anti = section_bullets(fixed_body, "## Anti-patterns")
    for bullet in fixed_anti:
        if bullet not in bad_anti and bullet:
            actions.append(("ADD_COUNTEREXAMPLE", "body.antipatterns", bullet))

    # 4. Lines removed in fixed (best-effort, line-level diff)
    bad_lines = [ln for ln in bad_body.splitlines() if ln.strip()]
    fixed_set = set(ln for ln in fixed_body.splitlines() if ln.strip())
    for ln in bad_lines:
        if ln not in fixed_set and not ln.startswith("##") and not ln.startswith("- "):
            stripped = ln.strip()
            if stripped and not any(a[2] == stripped for a in actions):
                actions.append(("DELETE_CLAUSE", stripped, ""))

    # 5. Fallback
    if not actions:
        return "ACTION: NOOP\n"

    blocks = []
    for action, target, patch in actions:
        if action == "DELETE_CLAUSE":
            blocks.append(f"ACTION: {action}\nTARGET: {target}\n")
        else:
            blocks.append(f'ACTION: {action}\nTARGET: {target}\nPATCH: "{patch}"\n')
    return "\n---\n".join(blocks)


def reconstruct_pairs(jobs_root: Path) -> Iterator[DefectPair]:
    """Walk all drift seeds and emit DefectPair entries for those with on-disk artifacts."""
    for seed in all_drift_seeds():
        located = locate_skill_snapshot(seed, jobs_root)
        if located is None:
            continue
        bad_md, fixed_md = located
        try:
            edit_seq = diff_to_action_sequence(bad_md, fixed_md, seed.drift_class)
        except NotImplementedError:
            edit_seq = ""
        yield DefectPair(
            drift_id=seed.drift_id,
            drift_class=seed.drift_class,
            family=seed.family,
            skill_id=seed.skill_id,
            skill_bad_md=bad_md,
            skill_fixed_md=fixed_md,
            gold_edit_sequence=edit_seq,
            source_trial_uri=f"{seed.source_run}/{seed.family}",
        )


def dump_defect_pairs(pairs, out_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with out_path.open("w") as f:
        for p in pairs:
            f.write(json.dumps(p.to_dict()) + "\n")
            n += 1
    return n
