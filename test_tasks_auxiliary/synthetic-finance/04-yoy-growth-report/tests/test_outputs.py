import pytest
import pandas as pd
import numpy as np
import os

OUTPUT_PATH = "/root/yoy_growth_report.csv"

@pytest.fixture(scope="module")
def report():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    df = pd.read_csv(OUTPUT_PATH)
    return df

def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)

def test_columns(report):
    expected_cols = [
        "Year", "Q1", "Q2", "Q3", "Q4",
        "Annual_Total", "YoY_Total_Growth",
        "YoY_Q1_Growth", "YoY_Q2_Growth",
        "YoY_Q3_Growth", "YoY_Q4_Growth"
    ]
    assert list(report.columns) == expected_cols, f"Columns mismatch: {list(report.columns)}"

def test_row_count(report):
    # Should have 3 rows (2021, 2022, 2023)
    assert len(report) == 3

def test_years_ascending(report):
    years = list(report["Year"])
    assert years == sorted(years)
    assert years == [2021, 2022, 2023]

def test_annual_totals(report):
    row_2021 = report[report["Year"] == 2021].iloc[0]
    row_2022 = report[report["Year"] == 2022].iloc[0]
    row_2023 = report[report["Year"] == 2023].iloc[0]

    assert abs(row_2021["Annual_Total"] - (100.0 + 110.0 + 120.0 + 130.0)) < 0.01
    assert abs(row_2022["Annual_Total"] - (110.0 + 121.0 + 132.0 + 143.0)) < 0.01
    assert abs(row_2023["Annual_Total"] - (130.0 + 145.0 + 155.0 + 165.0)) < 0.01

def test_first_year_growth_is_nan(report):
    row_2021 = report[report["Year"] == 2021].iloc[0]
    for col in ["YoY_Total_Growth", "YoY_Q1_Growth", "YoY_Q2_Growth", "YoY_Q3_Growth", "YoY_Q4_Growth"]:
        assert pd.isna(row_2021[col]), f"Expected NaN for 2021 {col}, got {row_2021[col]}"

def test_2022_yoy_total_growth(report):
    row = report[report["Year"] == 2022].iloc[0]
    total_2021 = 100.0 + 110.0 + 120.0 + 130.0  # 460
    total_2022 = 110.0 + 121.0 + 132.0 + 143.0  # 506
    expected = round((total_2022 - total_2021) / total_2021 * 100, 2)
    assert abs(row["YoY_Total_Growth"] - expected) < 0.01, f"2022 YoY_Total_Growth: expected {expected}, got {row['YoY_Total_Growth']}"

def test_2022_quarterly_growth(report):
    row = report[report["Year"] == 2022].iloc[0]
    prior = {"Q1": 100.0, "Q2": 110.0, "Q3": 120.0, "Q4": 130.0}
    curr  = {"Q1": 110.0, "Q2": 121.0, "Q3": 132.0, "Q4": 143.0}
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        expected = round((curr[q] - prior[q]) / prior[q] * 100, 2)
        got = row[f"YoY_{q}_Growth"]
        assert abs(got - expected) < 0.01, f"2022 YoY_{q}_Growth: expected {expected}, got {got}"

def test_2023_yoy_total_growth(report):
    row = report[report["Year"] == 2023].iloc[0]
    total_2022 = 110.0 + 121.0 + 132.0 + 143.0  # 506
    total_2023 = 130.0 + 145.0 + 155.0 + 165.0  # 595
    expected = round((total_2023 - total_2022) / total_2022 * 100, 2)
    assert abs(row["YoY_Total_Growth"] - expected) < 0.01, f"2023 YoY_Total_Growth: expected {expected}, got {row['YoY_Total_Growth']}"

def test_2023_quarterly_growth(report):
    row = report[report["Year"] == 2023].iloc[0]
    prior = {"Q1": 110.0, "Q2": 121.0, "Q3": 132.0, "Q4": 143.0}
    curr  = {"Q1": 130.0, "Q2": 145.0, "Q3": 155.0, "Q4": 165.0}
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        expected = round((curr[q] - prior[q]) / prior[q] * 100, 2)
        got = row[f"YoY_{q}_Growth"]
        assert abs(got - expected) < 0.01, f"2023 YoY_{q}_Growth: expected {expected}, got {got}"

def test_negative_wrong_growth_value(report):
    # The 2022 YoY_Total_Growth must NOT be 0 or 100 (sanity / negative test)
    row = report[report["Year"] == 2022].iloc[0]
    assert row["YoY_Total_Growth"] != 0.0, "YoY_Total_Growth should not be 0"
    assert row["YoY_Total_Growth"] != 100.0, "YoY_Total_Growth should not be 100"
    # Must be close to 10.0
    assert abs(row["YoY_Total_Growth"] - 10.0) < 0.1

def test_negative_wrong_columns_rejected():
    df = pd.read_csv(OUTPUT_PATH)
    wrong_cols = ["Year", "Total", "Growth"]
    assert list(df.columns) != wrong_cols, "Output has wrong simplified columns"
