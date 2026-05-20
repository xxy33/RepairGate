import json
import os
import pytest

REPORT_PATH = "/root/link_report.json"


@pytest.fixture(scope="module")
def report():
    assert os.path.exists(REPORT_PATH), f"Report file not found: {REPORT_PATH}"
    with open(REPORT_PATH, "r") as f:
        data = json.load(f)
    return data


def test_report_top_level_keys(report):
    assert "broken" in report
    assert "valid" in report
    assert "summary" in report


def test_summary_keys(report):
    s = report["summary"]
    assert "total_links" in s
    assert "broken_count" in s
    assert "valid_count" in s


def test_summary_counts_consistent(report):
    s = report["summary"]
    assert s["total_links"] == s["broken_count"] + s["valid_count"]
    assert s["broken_count"] == len(report["broken"])
    assert s["valid_count"] == len(report["valid"])


def test_broken_links_correct(report):
    broken = [tuple(sorted(d.items())) for d in report["broken"]]
    broken_set = set(broken)
    # index.md links to missing.md which does not exist
    assert (("source", "index.md"), ("target", "missing.md")) in broken_set
    # guide.md links to nonexistent.md which does not exist
    assert (("source", "guide.md"), ("target", "nonexistent.md")) in broken_set


def test_valid_links_correct(report):
    valid = [tuple(sorted(d.items())) for d in report["valid"]]
    valid_set = set(valid)
    # index.md links to guide.md which exists
    assert (("source", "index.md"), ("target", "guide.md")) in valid_set
    # index.md links to about.md which exists
    assert (("source", "index.md"), ("target", "about.md")) in valid_set
    # guide.md links to about.md which exists
    assert (("source", "guide.md"), ("target", "about.md")) in valid_set


def test_external_links_not_included(report):
    all_entries = report["broken"] + report["valid"]
    for entry in all_entries:
        assert not entry["target"].startswith("http"), (
            f"External link should not appear in report: {entry}"
        )


def test_anchor_stripped_from_target(report):
    all_entries = report["broken"] + report["valid"]
    for entry in all_entries:
        assert "#" not in entry["target"], (
            f"Anchor fragment should be stripped from target: {entry}"
        )


def test_deduplication(report):
    broken_pairs = [(d["source"], d["target"]) for d in report["broken"]]
    valid_pairs = [(d["source"], d["target"]) for d in report["valid"]]
    assert len(broken_pairs) == len(set(broken_pairs)), "Broken entries are not deduplicated"
    assert len(valid_pairs) == len(set(valid_pairs)), "Valid entries are not deduplicated"


def test_sorted_order(report):
    def check_sorted(entries, label):
        pairs = [(d["source"], d["target"]) for d in entries]
        assert pairs == sorted(pairs), f"{label} entries are not sorted by (source, target)"
    check_sorted(report["broken"], "broken")
    check_sorted(report["valid"], "valid")


def test_no_same_page_anchors(report):
    all_entries = report["broken"] + report["valid"]
    for entry in all_entries:
        # Same-page anchors like #section should not appear
        assert entry["target"] != "", "Target should not be empty"
        assert entry["target"].endswith(".md"), (
            f"Target should end with .md: {entry}"
        )


def test_exact_broken_count(report):
    # We expect exactly 2 broken links (index.md->missing.md, guide.md->nonexistent.md)
    assert report["summary"]["broken_count"] == 2, (
        f"Expected 2 broken links, got {report['summary']['broken_count']}"
    )


def test_exact_valid_count(report):
    # index.md->guide.md, index.md->about.md, guide.md->about.md
    # about.md links to index.md (valid)
    # guide.md links to about.md#details -> about.md (valid, deduplicated with above? no, different target text but same file)
    # Let's count: index->guide, index->about, guide->about, about->index = 4 valid
    assert report["summary"]["valid_count"] == 4, (
        f"Expected 4 valid links, got {report['summary']['valid_count']}"
    )


def test_json_indentation():
    with open(REPORT_PATH, "r") as f:
        raw = f.read()
    # Re-serialize to check 2-space indentation
    data = json.loads(raw)
    expected = json.dumps(data, indent=2)
    assert raw.strip() == expected.strip(), "JSON file must use 2-space indentation"


def test_negative_wrong_broken_count(report):
    # Negative test: broken count should NOT be 0 (there ARE broken links)
    assert report["summary"]["broken_count"] != 0, (
        "Broken count should not be 0; there are broken links in the sample data"
    )


def test_negative_nonexistent_file_not_valid(report):
    valid_pairs = {(d["source"], d["target"]) for d in report["valid"]}
    # missing.md should NOT appear as a valid link target
    assert ("index.md", "missing.md") not in valid_pairs, (
        "missing.md should be broken, not valid"
    )
    assert ("guide.md", "nonexistent.md") not in valid_pairs, (
        "nonexistent.md should be broken, not valid"
    )
