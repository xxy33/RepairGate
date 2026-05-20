import pytest
import json
import os

OUTPUT_FILE = "/root/redacted_document.txt"
INPUT_FILE = "/root/document.txt"
REDACTIONS_FILE = "/root/redactions.json"


def get_lines(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read().splitlines()


def test_output_file_exists():
    assert os.path.exists(OUTPUT_FILE), f"Output file {OUTPUT_FILE} does not exist."


def test_same_number_of_lines():
    input_lines = get_lines(INPUT_FILE)
    output_lines = get_lines(OUTPUT_FILE)
    assert len(output_lines) == len(input_lines), (
        f"Expected {len(input_lines)} lines, got {len(output_lines)}"
    )


def test_redactions_applied():
    output_lines = get_lines(OUTPUT_FILE)
    with open(REDACTIONS_FILE, "r", encoding="utf-8") as f:
        redactions = json.load(f)
    for r in redactions:
        para = r["paragraph"]
        label = r["label"]
        expected_token = f"[REDACTED:{label}]"
        assert expected_token in output_lines[para], (
            f"Expected '{expected_token}' in paragraph {para}, got: {output_lines[para]!r}"
        )


def test_ssn_redacted():
    output_lines = get_lines(OUTPUT_FILE)
    # Paragraph 1 contains SSN 123-45-6789 which should be redacted
    assert "123-45-6789" not in output_lines[1], (
        "SSN '123-45-6789' should have been redacted in paragraph 1"
    )
    assert "[REDACTED:SSN]" in output_lines[1], (
        "Expected [REDACTED:SSN] in paragraph 1"
    )


def test_name_redacted():
    output_lines = get_lines(OUTPUT_FILE)
    # Paragraph 0 has NAME redaction for 'John Doe'
    assert "John Doe" not in output_lines[0], (
        "NAME 'John Doe' should have been redacted in paragraph 0"
    )
    assert "[REDACTED:NAME]" in output_lines[0], (
        "Expected [REDACTED:NAME] in paragraph 0"
    )


def test_unredacted_lines_unchanged():
    input_lines = get_lines(INPUT_FILE)
    output_lines = get_lines(OUTPUT_FILE)
    with open(REDACTIONS_FILE, "r", encoding="utf-8") as f:
        redactions = json.load(f)
    redacted_paragraphs = set(r["paragraph"] for r in redactions)
    for i, (inp, out) in enumerate(zip(input_lines, output_lines)):
        if i not in redacted_paragraphs:
            assert inp == out, (
                f"Line {i} should be unchanged. Expected: {inp!r}, got: {out!r}"
            )


def test_negative_original_text_absent():
    output_lines = get_lines(OUTPUT_FILE)
    # The phone number in paragraph 2 must be redacted
    assert "555-867-5309" not in output_lines[2], (
        "Phone number '555-867-5309' should have been redacted in paragraph 2"
    )


def test_negative_wrong_placeholder_format():
    output_lines = get_lines(OUTPUT_FILE)
    # Ensure no wrong formats like [REDACTED] without label appear
    for i, line in enumerate(output_lines):
        import re
        bad = re.findall(r'\[REDACTED\]', line)
        assert not bad, (
            f"Found bare '[REDACTED]' without label on line {i}: {line!r}"
        )


def test_multiple_redactions_same_paragraph():
    output_lines = get_lines(OUTPUT_FILE)
    # Paragraph 3 has two redactions: EMAIL and ACCOUNT
    assert "[REDACTED:EMAIL]" in output_lines[3], (
        "Expected [REDACTED:EMAIL] in paragraph 3"
    )
    assert "[REDACTED:ACCOUNT]" in output_lines[3], (
        "Expected [REDACTED:ACCOUNT] in paragraph 3"
    )
    assert "alice@example.com" not in output_lines[3], (
        "Email should be redacted in paragraph 3"
    )
    assert "ACC-00987" not in output_lines[3], (
        "Account number should be redacted in paragraph 3"
    )


def test_paragraph4_unchanged():
    input_lines = get_lines(INPUT_FILE)
    output_lines = get_lines(OUTPUT_FILE)
    assert input_lines[4] == output_lines[4], (
        f"Paragraph 4 should be unchanged. Expected: {input_lines[4]!r}, got: {output_lines[4]!r}"
    )
