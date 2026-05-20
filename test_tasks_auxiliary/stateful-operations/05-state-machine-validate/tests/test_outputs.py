import json
import subprocess
import sys
import os
import pytest

REPORT_PATH = "/root/validation_report.json"
SCRIPT_PATH = "/root/validate_transitions.py"


@pytest.fixture(scope="module", autouse=True)
def run_script():
    result = subprocess.run(
        [sys.executable, SCRIPT_PATH],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.fail(
            f"Script exited with code {result.returncode}.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )


@pytest.fixture(scope="module")
def report():
    with open(REPORT_PATH, "r") as f:
        return json.load(f)


def test_report_file_exists():
    assert os.path.exists(REPORT_PATH), "validation_report.json was not created"


def test_report_top_level_keys(report):
    assert "total_transitions" in report
    assert "valid" in report
    assert "errors" in report


def test_total_transitions(report):
    # The sample CSV has 7 data rows
    assert report["total_transitions"] == 7


def test_valid_is_false(report):
    # The sample data contains deliberate errors
    assert report["valid"] is False


def test_errors_is_list(report):
    assert isinstance(report["errors"], list)


def test_errors_not_empty(report):
    assert len(report["errors"]) > 0, "Expected errors but got none"


def test_error_objects_have_required_fields(report):
    required_fields = {"step", "from_state", "to_state", "error"}
    for err in report["errors"]:
        assert required_fields.issubset(
            err.keys()
        ), f"Error object missing fields: {err}"


def test_invalid_initial_state_detected(report):
    # Step 1 uses 'idle' as from_state but initial_state is 'start' in the YAML
    # Actually in our sample, step 1 is correct (from_state == initial_state)
    # This test checks the error list does NOT contain spurious initial_state errors
    initial_errors = [e for e in report["errors"] if e["error"] == "invalid initial state"]
    # In our sample data, the first from_state IS the initial state, so no such error
    assert len(initial_errors) == 0, "Unexpected invalid initial state error"


def test_disallowed_transition_detected(report):
    disallowed = [e for e in report["errors"] if e["error"] == "disallowed transition"]
    assert len(disallowed) >= 1, "Expected at least one disallowed transition error"


def test_unknown_to_state_detected(report):
    unknown_to = [e for e in report["errors"] if e["error"] == "unknown to_state"]
    assert len(unknown_to) >= 1, "Expected at least one unknown to_state error"


def test_non_contiguous_transition_detected(report):
    non_contig = [e for e in report["errors"] if e["error"] == "non-contiguous transition"]
    assert len(non_contig) >= 1, "Expected at least one non-contiguous transition error"


def test_specific_disallowed_step(report):
    # Step 3: processing -> completed is disallowed (must go to reviewing first)
    step3_errors = [e for e in report["errors"] if e["step"] == 3]
    assert any(
        e["error"] == "disallowed transition" for e in step3_errors
    ), f"Expected disallowed transition at step 3, got: {step3_errors}"


def test_specific_unknown_to_state_step(report):
    # Step 5: reviewing -> limbo (unknown state)
    step5_errors = [e for e in report["errors"] if e["step"] == 5]
    assert any(
        e["error"] == "unknown to_state" for e in step5_errors
    ), f"Expected unknown to_state at step 5, got: {step5_errors}"


def test_specific_non_contiguous_step(report):
    # Step 6: from_state should follow to_state of step 5 but doesn't
    step6_errors = [e for e in report["errors"] if e["step"] == 6]
    assert any(
        e["error"] == "non-contiguous transition" for e in step6_errors
    ), f"Expected non-contiguous transition at step 6, got: {step6_errors}"


def test_negative_valid_is_not_true(report):
    # Negative test: a valid=True report would be wrong for this data
    assert report["valid"] is not True, "Report incorrectly claims all transitions are valid"


def test_negative_errors_not_wrong_type(report):
    # Negative test: errors must be a list, not a dict or string
    assert not isinstance(report["errors"], dict)
    assert not isinstance(report["errors"], str)


def test_error_strings_are_valid_enum(report):
    valid_errors = {
        "invalid initial state",
        "unknown from_state",
        "unknown to_state",
        "disallowed transition",
        "non-contiguous transition",
    }
    for err in report["errors"]:
        assert err["error"] in valid_errors, f"Unrecognised error string: {err['error']}"
