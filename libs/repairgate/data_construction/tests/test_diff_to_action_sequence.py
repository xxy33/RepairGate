"""Round-trip tests for diff_to_action_sequence + apply_edit_sequence."""

from __future__ import annotations

import pytest

from libs.repairgate.action_space import apply_edit_sequence, parse_edit_sequence
from libs.repairgate.data_construction.defect_injection import diff_to_action_sequence


def _make_skill(
    description: str,
    preconditions: list[str] | None = None,
    antipatterns: list[str] | None = None,
) -> str:
    fm = f"---\nname: test-skill\ndescription: {description}\n---\n\n# Test Skill\n\n"
    if preconditions:
        fm += "## Preconditions\n\n" + "\n".join(f"- {p}" for p in preconditions) + "\n\n"
    if antipatterns:
        fm += "## Anti-patterns\n\n" + "\n".join(f"- {a}" for a in antipatterns) + "\n"
    return fm


def test_tighten_when_to_apply_round_trip() -> None:
    bad = _make_skill("Harmonize lab data")
    fixed = _make_skill("adult clinical panels only; do NOT apply to neonatal data")
    seq = diff_to_action_sequence(bad, fixed, "D3")
    assert "TIGHTEN_WHEN_TO_APPLY" in seq
    applied = apply_edit_sequence(bad, parse_edit_sequence(seq))
    assert "adult clinical panels only" in applied


def test_add_precondition_round_trip() -> None:
    bad = _make_skill("Process xlsx files")
    fixed = _make_skill(
        "Process xlsx files",
        preconditions=["input must be xlsx", "no merged cells"],
    )
    seq = diff_to_action_sequence(bad, fixed, "D2")
    assert seq.count("ADD_PRECONDITION") == 2
    applied = apply_edit_sequence(bad, parse_edit_sequence(seq))
    assert "input must be xlsx" in applied
    assert "no merged cells" in applied


def test_add_counterexample_round_trip() -> None:
    bad = _make_skill("Pivot rollup")
    fixed = _make_skill(
        "Pivot rollup",
        antipatterns=["Do NOT use when subtotal rows are absent"],
    )
    seq = diff_to_action_sequence(bad, fixed, "D2")
    assert "ADD_COUNTEREXAMPLE" in seq
    applied = apply_edit_sequence(bad, parse_edit_sequence(seq))
    assert "Do NOT use when subtotal rows are absent" in applied


def test_noop_when_identical() -> None:
    md = _make_skill("Unchanged skill")
    seq = diff_to_action_sequence(md, md, "edge")
    assert "NOOP" in seq


def test_chained_edits_apply_in_order() -> None:
    bad = _make_skill("Old description")
    fixed = _make_skill(
        "New tighter description",
        preconditions=["pre A"],
        antipatterns=["anti B"],
    )
    seq = diff_to_action_sequence(bad, fixed, "D3")
    applied = apply_edit_sequence(bad, parse_edit_sequence(seq))
    assert "New tighter description" in applied
    assert "pre A" in applied
    assert "anti B" in applied


def test_proxy_gate_label_routing() -> None:
    """Sanity-check that Eq. (3) routing matches the spec."""
    from libs.repairgate.data_construction.counterfactual_table import (
        compute_cf_entries,
    )
    from libs.repairgate.data_construction.schema import RolloutOutcome

    def mk(r_with: float, r_no: float, task: str) -> dict:
        return {
            "with_skill": RolloutOutcome(task, "fam", "with_skill", "", [], r_with > 0, r_with),
            "no_skill": RolloutOutcome(task, "fam", "no_skill", "", [], r_no > 0, r_no),
        }

    pairs = {
        "task-apply": mk(1.0, 0.0, "task-apply"),
        "task-repair": mk(0.0, 1.0, "task-repair"),
        "task-abstain": mk(0.0, 0.0, "task-abstain"),
    }
    out = {e.task_id: e.proxy_label for e in compute_cf_entries(pairs)}
    assert out == {"task-apply": "apply", "task-repair": "repair", "task-abstain": "abstain"}


def test_skill_causal_promotes_to_repair() -> None:
    from libs.repairgate.data_construction.counterfactual_table import (
        compute_cf_entries,
    )
    from libs.repairgate.data_construction.schema import RolloutOutcome

    pairs = {
        "t": {
            "with_skill": RolloutOutcome("t", "fam", "with_skill", "", [], False, 0.0),
            "no_skill": RolloutOutcome("t", "fam", "no_skill", "", [], False, 0.0),
        }
    }
    out_no_flag = list(compute_cf_entries(pairs))
    out_with_flag = list(compute_cf_entries(pairs, skill_causal_flags={"t": 1}))
    assert out_no_flag[0].proxy_label == "abstain"
    assert out_with_flag[0].proxy_label == "repair"
