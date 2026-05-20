import pytest
import os
import re

OUTPUT_PATH = "/root/report.md"


@pytest.fixture(scope="module")
def md_content():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
        return f.read()


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)


def test_h1_heading(md_content):
    assert "# Quarterly Sales Report" in md_content


def test_h2_heading(md_content):
    assert "## Summary" in md_content


def test_h3_heading(md_content):
    assert "### Details" in md_content


def test_paragraph_text(md_content):
    assert "This report covers Q3 performance." in md_content


def test_bold_text(md_content):
    assert "**Total Revenue**" in md_content


def test_italic_text(md_content):
    assert "*preliminary*" in md_content


def test_unordered_list(md_content):
    assert "- North Region" in md_content
    assert "- South Region" in md_content


def test_ordered_list(md_content):
    assert "1. Increase sales" in md_content
    assert "2. Reduce costs" in md_content


def test_top_level_table_header_row(md_content):
    # Header row should exist
    assert "| Region | Q1 | Q2 | Q3 |" in md_content or \
           "|Region|Q1|Q2|Q3|" in md_content or \
           "| Region | Q1 | Q2 | Q3 |" in md_content or \
           re.search(r"\|\s*Region\s*\|\s*Q1\s*\|\s*Q2\s*\|\s*Q3\s*\|", md_content)


def test_top_level_table_separator(md_content):
    # There must be a separator line like |---|---|---|
    assert re.search(r"\|\s*-+\s*\|\s*-+\s*\|", md_content), \
        "No GFM table separator row found"


def test_top_level_table_data_rows(md_content):
    assert re.search(r"\|\s*North\s*\|", md_content)
    assert re.search(r"\|\s*South\s*\|", md_content)


def test_nested_table_is_flattened(md_content):
    # Nested table should NOT produce its own separator row inside a cell
    # Instead it should appear as inline text within a cell
    # Check that the nested table content appears inline (not as a standalone table block)
    lines = md_content.splitlines()
    # Find lines containing the nested table cell content
    nested_lines = [l for l in lines if "Budget" in l and "Actual" in l]
    assert len(nested_lines) > 0, "Nested table content (Budget/Actual) not found"
    # Ensure nested content is inside a table row (starts with |)
    for line in nested_lines:
        stripped = line.strip()
        if "Budget" in stripped and "Actual" in stripped:
            # It should be part of a table row or inline text, not a standalone separator
            assert not re.match(r"^\|[-\s|]+\|$", stripped), \
                "Nested table appears to have its own separator row at top level"


def test_no_raw_html_tags(md_content):
    # No raw block-level HTML tags should remain
    forbidden = ["<table", "<tr", "<td", "<th", "<h1", "<h2", "<h3",
                 "<ul", "<ol", "<li", "<p>", "</p>"]
    for tag in forbidden:
        assert tag.lower() not in md_content.lower(), \
            f"Raw HTML tag found in output: {tag}"


def test_negative_wrong_heading_format(md_content):
    # HTML heading tags must not appear as-is
    assert "<h1>" not in md_content
    assert "</h1>" not in md_content


def test_negative_empty_file(md_content):
    assert len(md_content.strip()) > 50, "Output file appears to be empty or too short"
