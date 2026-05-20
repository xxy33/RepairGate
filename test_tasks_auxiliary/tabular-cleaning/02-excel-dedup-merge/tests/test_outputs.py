import pytest
import pandas as pd
import os

OUTPUT_PATH = "/root/merged_output.csv"

@pytest.fixture(scope="module")
def result_df():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    df = pd.read_csv(OUTPUT_PATH)
    return df

def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)

def test_columns(result_df):
    assert list(result_df.columns) == ["id", "name", "email", "score"], \
        f"Unexpected columns: {list(result_df.columns)}"

def test_row_count(result_df):
    # snapshot_A has ids: 1,2,3,4,5
    # snapshot_B has ids: 1,3,5,6,7
    # Union of ids: 1,2,3,4,5,6,7 => 7 unique rows
    assert len(result_df) == 7, f"Expected 7 rows, got {len(result_df)}"

def test_no_duplicate_ids(result_df):
    assert result_df["id"].nunique() == len(result_df), "Duplicate ids found in output"

def test_sorted_by_id(result_df):
    ids = list(result_df["id"])
    assert ids == sorted(ids), f"Rows are not sorted by id: {ids}"

def test_snapshot_b_takes_precedence(result_df):
    # id=1 is in both; snapshot_B has email=alice@new.com, score=95
    row = result_df[result_df["id"] == 1].iloc[0]
    assert row["email"] == "alice@new.com", \
        f"Expected alice@new.com for id=1, got {row['email']}"
    assert int(row["score"]) == 95, \
        f"Expected score=95 for id=1, got {row['score']}"

def test_snapshot_b_takes_precedence_id3(result_df):
    # id=3 is in both; snapshot_B has name=Charlie_B, score=77
    row = result_df[result_df["id"] == 3].iloc[0]
    assert row["name"] == "Charlie_B", \
        f"Expected Charlie_B for id=3, got {row['name']}"
    assert int(row["score"]) == 77, \
        f"Expected score=77 for id=3, got {row['score']}"

def test_snapshot_a_only_rows(result_df):
    # id=2 and id=4 exist only in snapshot_A
    row2 = result_df[result_df["id"] == 2].iloc[0]
    assert row2["name"] == "Bob"
    assert row2["email"] == "bob@example.com"
    assert int(row2["score"]) == 72

    row4 = result_df[result_df["id"] == 4].iloc[0]
    assert row4["name"] == "Diana"
    assert row4["email"] == "diana@example.com"
    assert int(row4["score"]) == 88

def test_snapshot_b_only_rows(result_df):
    # id=6 and id=7 exist only in snapshot_B
    row6 = result_df[result_df["id"] == 6].iloc[0]
    assert row6["name"] == "Frank"
    assert row6["email"] == "frank@example.com"
    assert int(row6["score"]) == 61

    row7 = result_df[result_df["id"] == 7].iloc[0]
    assert row7["name"] == "Grace"
    assert row7["email"] == "grace@example.com"
    assert int(row7["score"]) == 99

def test_negative_wrong_precedence(result_df):
    # Make sure snapshot_A values are NOT used for id=1 (score should not be 80)
    row = result_df[result_df["id"] == 1].iloc[0]
    assert int(row["score"]) != 80, \
        "Incorrectly used snapshot_A value for id=1 (score should be 95, not 80)"
    assert row["email"] != "alice@example.com", \
        "Incorrectly used snapshot_A email for id=1"

def test_negative_missing_rows(result_df):
    # All 7 ids must be present
    expected_ids = {1, 2, 3, 4, 5, 6, 7}
    actual_ids = set(result_df["id"].tolist())
    assert expected_ids == actual_ids, \
        f"Missing or extra ids. Expected {expected_ids}, got {actual_ids}"
