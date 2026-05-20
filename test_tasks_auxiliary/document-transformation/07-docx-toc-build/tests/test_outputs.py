import json
import os
import pytest

TOC_PATH = "/root/toc.json"

EXPECTED_TOC = [
    {"level": 1, "title": "Introduction"},
    {"level": 2, "title": "Background"},
    {"level": 2, "title": "Motivation"},
    {"level": 1, "title": "Methods"},
    {"level": 2, "title": "Data Collection"},
    {"level": 1, "title": "Results"},
    {"level": 2, "title": "Quantitative Analysis"},
    {"level": 2, "title": "Qualitative Analysis"},
    {"level": 1, "title": "Conclusion"},
]


def load_toc():
    assert os.path.exists(TOC_PATH), f"{TOC_PATH} does not exist"
    with open(TOC_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def test_toc_file_exists():
    assert os.path.exists(TOC_PATH), f"{TOC_PATH} does not exist"


def test_toc_is_valid_json():
    data = load_toc()
    assert isinstance(data, dict), "Top-level value must be a JSON object"


def test_toc_top_level_keys():
    data = load_toc()
    assert set(data.keys()) == {"toc"}, f"Expected only key 'toc', got {set(data.keys())}"


def test_toc_is_list():
    data = load_toc()
    assert isinstance(data["toc"], list), "'toc' must be a JSON array"


def test_toc_length():
    data = load_toc()
    assert len(data["toc"]) == len(EXPECTED_TOC), (
        f"Expected {len(EXPECTED_TOC)} entries, got {len(data['toc'])}"
    )


def test_toc_entries_have_correct_keys():
    data = load_toc()
    for i, entry in enumerate(data["toc"]):
        assert set(entry.keys()) == {"level", "title"}, (
            f"Entry {i} has unexpected keys: {set(entry.keys())}"
        )


def test_toc_levels_are_integers():
    data = load_toc()
    for i, entry in enumerate(data["toc"]):
        assert isinstance(entry["level"], int), (
            f"Entry {i} 'level' is not an integer: {entry['level']!r}"
        )


def test_toc_correct_order_and_content():
    data = load_toc()
    for i, (actual, expected) in enumerate(zip(data["toc"], EXPECTED_TOC)):
        assert actual["level"] == expected["level"], (
            f"Entry {i}: expected level {expected['level']}, got {actual['level']}"
        )
        assert actual["title"] == expected["title"], (
            f"Entry {i}: expected title {expected['title']!r}, got {actual['title']!r}"
        )


def test_toc_levels_only_1_or_2():
    data = load_toc()
    for i, entry in enumerate(data["toc"]):
        assert entry["level"] in (1, 2), (
            f"Entry {i} has invalid level {entry['level']}; only 1 or 2 allowed"
        )


# --- Negative tests ---

def test_toc_not_empty():
    data = load_toc()
    assert len(data["toc"]) > 0, "TOC must not be empty"


def test_toc_no_wrong_titles():
    """Body text like 'This is a paragraph.' must not appear in TOC."""
    data = load_toc()
    forbidden = {
        "This is a paragraph.",
        "Normal text here.",
        "Some body content.",
        "More body text.",
        "Further details.",
        "Observed outcomes.",
        "Final remarks.",
    }
    titles = {entry["title"] for entry in data["toc"]}
    intersection = titles & forbidden
    assert not intersection, f"TOC contains non-heading text: {intersection}"


def test_toc_no_level_3_or_higher():
    data = load_toc()
    bad = [e for e in data["toc"] if e["level"] >= 3]
    assert not bad, f"TOC contains level >= 3 entries: {bad}"


def test_toc_titles_stripped():
    data = load_toc()
    for entry in data["toc"]:
        assert entry["title"] == entry["title"].strip(), (
            f"Title {entry['title']!r} has leading/trailing whitespace"
        )
