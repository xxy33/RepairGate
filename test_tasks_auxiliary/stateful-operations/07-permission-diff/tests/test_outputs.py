import json
import pytest
from pathlib import Path

REPORT_PATH = Path("/root/perm_drift_report.json")

@pytest.fixture(scope="module")
def report():
    assert REPORT_PATH.exists(), "Output file /root/perm_drift_report.json not found"
    with open(REPORT_PATH) as f:
        data = json.load(f)
    return data


def test_top_level_keys_present(report):
    for key in ("added", "removed", "modified", "unchanged"):
        assert key in report, f"Missing top-level key: {key}"


def test_types(report):
    assert isinstance(report["added"], dict)
    assert isinstance(report["removed"], dict)
    assert isinstance(report["modified"], dict)
    assert isinstance(report["unchanged"], list)


def test_added_resources(report):
    added = report["added"]
    # /data/new_resource was added in after snapshot
    assert "/data/new_resource" in added, "Missing added resource /data/new_resource"
    entry = added["/data/new_resource"]
    assert entry["owner"] == "deploy"
    assert entry["group"] == "devops"
    assert entry["mode"] == "rwxr-x---"
    assert set(entry["acl"]) == {"charlie:rw"}


def test_removed_resources(report):
    removed = report["removed"]
    # /data/deprecated was in before but not after
    assert "/data/deprecated" in removed, "Missing removed resource /data/deprecated"
    entry = removed["/data/deprecated"]
    assert entry["owner"] == "admin"
    assert entry["mode"] == "rwx------"


def test_modified_resources_only_changed_fields(report):
    modified = report["modified"]
    # /data/logs had mode changed
    assert "/data/logs" in modified, "Missing modified resource /data/logs"
    entry = modified["/data/logs"]
    assert "before" in entry and "after" in entry
    # Only mode changed
    assert "mode" in entry["before"]
    assert "mode" in entry["after"]
    assert entry["before"]["mode"] == "rwxr-xr--"
    assert entry["after"]["mode"] == "rwxrwxr--"
    # owner/group/acl did NOT change, so should NOT appear
    assert "owner" not in entry["before"]
    assert "owner" not in entry["after"]
    assert "group" not in entry["before"]
    assert "acl" not in entry["before"]


def test_modified_acl_change(report):
    modified = report["modified"]
    # /data/reports had acl changed
    assert "/data/reports" in modified, "Missing modified resource /data/reports"
    entry = modified["/data/reports"]
    assert "acl" in entry["before"] or "acl" in entry["after"]
    # mode/owner/group unchanged -> not present
    assert "mode" not in entry.get("before", {})
    assert "owner" not in entry.get("before", {})


def test_unchanged_is_sorted_list(report):
    unchanged = report["unchanged"]
    assert unchanged == sorted(unchanged), "unchanged list is not sorted"


def test_unchanged_correct_resources(report):
    unchanged = report["unchanged"]
    # /data/configs is identical in both snapshots
    assert "/data/configs" in unchanged
    # /data/logs was modified, should NOT be in unchanged
    assert "/data/logs" not in unchanged
    # /data/new_resource only exists in after, should NOT be in unchanged
    assert "/data/new_resource" not in unchanged
    # /data/deprecated only exists in before, should NOT be in unchanged
    assert "/data/deprecated" not in unchanged


def test_no_overlap_between_categories(report):
    added_keys = set(report["added"].keys())
    removed_keys = set(report["removed"].keys())
    modified_keys = set(report["modified"].keys())
    unchanged_keys = set(report["unchanged"])
    all_sets = [added_keys, removed_keys, modified_keys, unchanged_keys]
    for i, s1 in enumerate(all_sets):
        for j, s2 in enumerate(all_sets):
            if i != j:
                overlap = s1 & s2
                assert not overlap, f"Overlap between category {i} and {j}: {overlap}"


def test_negative_wrong_category(report):
    # /data/configs is unchanged, must NOT appear in added, removed, or modified
    assert "/data/configs" not in report["added"]
    assert "/data/configs" not in report["removed"]
    assert "/data/configs" not in report["modified"]


def test_negative_modified_has_both_before_after(report):
    for path, entry in report["modified"].items():
        assert "before" in entry, f"{path} modified entry missing 'before'"
        assert "after" in entry, f"{path} modified entry missing 'after'"
        # The before/after must have the same keys
        assert set(entry["before"].keys()) == set(entry["after"].keys()), \
            f"{path}: before and after keys differ"


def test_modified_owner_and_acl_change(report):
    modified = report["modified"]
    # /data/secrets had owner AND acl changed
    assert "/data/secrets" in modified
    entry = modified["/data/secrets"]
    assert "owner" in entry["before"] and "owner" in entry["after"]
    assert entry["before"]["owner"] == "root"
    assert entry["after"]["owner"] == "secops"
    assert "acl" in entry["before"] and "acl" in entry["after"]
    assert set(entry["before"]["acl"]) == {"alice:r"}
    assert set(entry["after"]["acl"]) == {"alice:r", "bob:rw"}
    # mode and group unchanged
    assert "mode" not in entry["before"]
    assert "group" not in entry["before"]
