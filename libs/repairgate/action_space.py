"""Structured edit action space for RepairGate.

A skill file (SKILL.md) is modified by applying a sequence of discrete edit
actions from a fixed 7-action vocabulary. Actions are parsed from the policy's
string output into typed operations, then applied to produce a new SKILL.md.

This is deliberately more constrained than free-form LLM rewriting: we want
the RL policy to learn *what kind of edit* to make, not a general text
generation task. The constrained action space also enables:
- efficient tokenization during training
- interpretable per-action credit assignment
- straightforward ablation (E3: full 7-ops vs atomic 3-ops)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class EditAction(str, Enum):
    """Seven edit operations on a skill's SKILL.md content."""

    # 1. Add a precondition/constraint that narrows when skill applies.
    ADD_PRECONDITION = "ADD_PRECONDITION"

    # 2. Tighten the 'description' frontmatter / when_to_apply clause.
    TIGHTEN_WHEN_TO_APPLY = "TIGHTEN_WHEN_TO_APPLY"

    # 3. Append a counterexample section warning against misapplication.
    ADD_COUNTEREXAMPLE = "ADD_COUNTEREXAMPLE"

    # 4. Split skill into two narrower skills (generates a new sibling).
    SPLIT = "SPLIT"

    # 5. Merge with another skill (requires target_skill_id).
    MERGE = "MERGE"

    # 6. Delete a specific clause/section/line from the skill body.
    DELETE_CLAUSE = "DELETE_CLAUSE"

    # 7. Leave skill unchanged (important as an explicit signal).
    NOOP = "NOOP"


class GateDecision(str, Enum):
    """Three-way gate decision output by the gate head."""

    APPLY = "APPLY"          # Use skill as-is
    ABSTAIN = "ABSTAIN"      # Do not use skill for this task
    REQUEST_REPAIR = "REQUEST_REPAIR"  # Route to repair head before use


EDIT_ACTIONS: list[str] = [a.value for a in EditAction]
GATE_DECISIONS: list[str] = [g.value for g in GateDecision]


@dataclass(frozen=True)
class Edit:
    """A single parsed edit operation."""

    action: EditAction
    target: str = ""       # e.g. "description.when_to_apply", "body.examples[0]"
    patch: str = ""        # free-text content for the edit
    extras: dict[str, Any] = field(default_factory=dict)


# ----------------------- Parsing -----------------------

# Expected format from policy output (one or more blocks separated by "---"):
#   ACTION: ADD_PRECONDITION
#   TARGET: description.when_to_apply
#   PATCH: "only when input is an xlsx file with ..."
#   ---
#   ACTION: ADD_COUNTEREXAMPLE
#   TARGET: body.examples
#   PATCH: "Do NOT use when workbook contains merged cells."
_ACTION_BLOCK_RE = re.compile(
    r"ACTION:\s*(?P<action>[A-Z_]+)\s*\n"
    r"(?:TARGET:\s*(?P<target>.*?)\s*\n)?"
    r"(?:PATCH:\s*(?P<patch>(?:.|\n)*?))?"
    r"(?=\n\s*---|\n\s*ACTION:|\Z)",
    re.MULTILINE,
)


def parse_edit_sequence(text: str) -> list[Edit]:
    """Parse policy's text output into a list of Edit ops.

    Lenient parser: unknown actions are skipped with a warning; extra whitespace
    in PATCH values is preserved (multi-line patches are supported).
    """
    edits: list[Edit] = []
    for m in _ACTION_BLOCK_RE.finditer(text):
        raw_action = m.group("action").strip()
        try:
            action = EditAction(raw_action)
        except ValueError:
            # Silently drop unknown actions; training reward should discourage them
            continue

        target = (m.group("target") or "").strip()
        patch = (m.group("patch") or "").strip().strip('"')
        edits.append(Edit(action=action, target=target, patch=patch))

    # If nothing parsed but text non-empty, treat as NOOP
    if not edits and text.strip():
        edits.append(Edit(action=EditAction.NOOP))

    return edits


# ----------------------- Apply -----------------------


def apply_edit_sequence(skill_md: str, edits: list[Edit]) -> str:
    """Apply a sequence of edits to an existing SKILL.md string, return new content.

    Edits are applied in order; later edits see results of earlier ones. SPLIT
    and MERGE return the primary skill content only; the sibling creation
    should be handled at the library-level controller (not here).
    """
    current = skill_md
    for e in edits:
        current = _apply_one(current, e)
    return current


def _apply_one(skill_md: str, edit: Edit) -> str:
    """Apply a single edit to skill_md. Pure function."""
    if edit.action == EditAction.NOOP:
        return skill_md

    if edit.action == EditAction.ADD_PRECONDITION:
        return _inject_section(skill_md, "## Preconditions", edit.patch)

    if edit.action == EditAction.TIGHTEN_WHEN_TO_APPLY:
        return _update_frontmatter_description(skill_md, edit.patch)

    if edit.action == EditAction.ADD_COUNTEREXAMPLE:
        return _inject_section(skill_md, "## Anti-patterns", edit.patch)

    if edit.action == EditAction.DELETE_CLAUSE:
        # target is a regex pattern or literal substring to remove
        if edit.target:
            try:
                pattern = re.compile(edit.target, re.MULTILINE)
                return pattern.sub("", skill_md)
            except re.error:
                # fall back to literal substring removal
                return skill_md.replace(edit.target, "")
        return skill_md

    if edit.action == EditAction.SPLIT:
        # Return original; caller handles second skill creation
        return skill_md

    if edit.action == EditAction.MERGE:
        # Return original; caller handles merging with sibling
        return skill_md

    return skill_md


# ----------------------- Helpers -----------------------


def _inject_section(skill_md: str, header: str, content: str) -> str:
    """Append a content block to an existing section (or create if missing)."""
    if not content:
        return skill_md

    bullet = f"- {content}" if not content.startswith("-") else content

    if header in skill_md:
        # Append bullet after the header's first paragraph/list
        return re.sub(
            rf"({re.escape(header)}\n(?:[^\n]*\n)*?)(?=\n##|\Z)",
            rf"\1{bullet}\n",
            skill_md,
            count=1,
        )
    else:
        # Append section at end
        if not skill_md.endswith("\n"):
            skill_md += "\n"
        return skill_md + f"\n{header}\n\n{bullet}\n"


_FRONTMATTER_RE = re.compile(
    r"^---\n(?P<body>.*?)\n---\n",
    re.DOTALL,
)
_DESCRIPTION_RE = re.compile(
    r"^(description:\s*)(.*)$",
    re.MULTILINE,
)


def _update_frontmatter_description(skill_md: str, new_desc: str) -> str:
    """Replace or append the `description:` line in YAML frontmatter."""
    if not new_desc:
        return skill_md

    m = _FRONTMATTER_RE.match(skill_md)
    if not m:
        return skill_md

    body = m.group("body")
    if _DESCRIPTION_RE.search(body):
        new_body = _DESCRIPTION_RE.sub(lambda _: f"description: {new_desc}", body)
    else:
        new_body = body + f"\ndescription: {new_desc}"

    return f"---\n{new_body}\n---\n" + skill_md[m.end() :]


# ----------------------- Example / Sanity check -----------------------


if __name__ == "__main__":
    sample_output = """ACTION: TIGHTEN_WHEN_TO_APPLY
TARGET: description
PATCH: "only when input is xlsx with merged cells and size > 5MB"
---
ACTION: ADD_COUNTEREXAMPLE
TARGET: body.examples
PATCH: "Do NOT use for CSV files or simple pivot tables."
---
ACTION: NOOP
"""
    edits = parse_edit_sequence(sample_output)
    print(f"Parsed {len(edits)} edits:")
    for e in edits:
        print(f"  {e.action.value}: target={e.target!r}, patch={e.patch[:50]!r}")

    sample_skill = """---
name: lab-harmonization
description: Harmonize lab data
---

# Lab Harmonization

Workflow for cleaning lab CSV.

## Core Steps
1. Parse values
2. Convert units
"""
    print("\n--- Before ---")
    print(sample_skill)
    result = apply_edit_sequence(sample_skill, edits)
    print("--- After ---")
    print(result)
