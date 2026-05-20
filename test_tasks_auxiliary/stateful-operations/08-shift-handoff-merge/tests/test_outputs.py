import json
import os
import pytest

OUTPUT_PATH = "/root/merged_handoff.json"
INPUT_DIR = "/root/shift_notes/"

SHIFT_ORDER = {"morning": 0, "afternoon": 1, "night": 2}
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@pytest.fixture(scope="module")
def output_data():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    with open(OUTPUT_PATH, "r") as f:
        data = json.load(f)
    return data


@pytest.fixture(scope="module")
def all_input_notes():
    notes = []
    for fname in os.listdir(INPUT_DIR):
        if fname.endswith(".json"):
            with open(os.path.join(INPUT_DIR, fname), "r") as f:
                entry = json.load(f)
            for note in entry["notes"]:
                notes.append({
                    "date": entry["date"],
                    "shift": entry["shift"],
                    "operator": entry["operator"],
                    "priority": note["priority"],
                    "message": note["message"],
                })
    return notes


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)


def test_output_is_valid_json(output_data):
    assert isinstance(output_data, dict)


def test_merged_notes_key_present(output_data):
    assert "merged_notes" in output_data
    assert isinstance(output_data["merged_notes"], list)


def test_summary_key_present(output_data):
    assert "summary" in output_data
    s = output_data["summary"]
    assert "total_notes" in s
    assert "by_priority" in s
    assert "by_shift" in s
    assert "operators" in s


def test_total_notes_count(output_data, all_input_notes):
    expected = len(all_input_notes)
    actual = output_data["summary"]["total_notes"]
    assert actual == expected, f"Expected total_notes={expected}, got {actual}"


def test_merged_notes_length_matches_total(output_data):
    assert len(output_data["merged_notes"]) == output_data["summary"]["total_notes"]


def test_by_priority_counts(output_data, all_input_notes):
    expected = {"high": 0, "medium": 0, "low": 0}
    for n in all_input_notes:
        expected[n["priority"]] += 1
    actual = output_data["summary"]["by_priority"]
    assert actual == expected


def test_by_shift_counts(output_data, all_input_notes):
    expected = {"morning": 0, "afternoon": 0, "night": 0}
    for n in all_input_notes:
        expected[n["shift"]] += 1
    actual = output_data["summary"]["by_shift"]
    assert actual == expected


def test_operators_sorted_unique(output_data, all_input_notes):
    expected = sorted(set(n["operator"] for n in all_input_notes))
    actual = output_data["summary"]["operators"]
    assert actual == expected


def test_merged_notes_sort_order(output_data):
    notes = output_data["merged_notes"]
    for i in range(len(notes) - 1):
        a = notes[i]
        b = notes[i + 1]
        key_a = (a["date"], SHIFT_ORDER[a["shift"]], PRIORITY_ORDER[a["priority"]], a["message"])
        key_b = (b["date"], SHIFT_ORDER[b["shift"]], PRIORITY_ORDER[b["priority"]], b["message"])
        assert key_a <= key_b, (
            f"Sort order violated at index {i}: {key_a} > {key_b}"
        )


def test_all_required_fields_in_notes(output_data):
    required = {"date", "shift", "operator", "priority", "message"}
    for i, note in enumerate(output_data["merged_notes"]):
        assert required.issubset(note.keys()), f"Note {i} missing fields: {required - note.keys()}"


def test_valid_shift_values(output_data):
    valid = {"morning", "afternoon", "night"}
    for note in output_data["merged_notes"]:
        assert note["shift"] in valid


def test_valid_priority_values(output_data):
    valid = {"high", "medium", "low"}
    for note in output_data["merged_notes"]:
        assert note["priority"] in valid


def test_negative_wrong_total(output_data):
    # The total_notes must NOT be 0 or negative
    assert output_data["summary"]["total_notes"] > 0


def test_negative_operators_not_unsorted(output_data):
    ops = output_data["summary"]["operators"]
    assert ops == sorted(ops), "Operators list is not sorted alphabetically"


def test_negative_notes_not_empty(output_data):
    assert len(output_data["merged_notes"]) > 0, "merged_notes should not be empty"
