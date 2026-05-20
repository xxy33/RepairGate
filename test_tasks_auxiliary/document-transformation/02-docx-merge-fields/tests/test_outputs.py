import os
import pytest
from docx import Document

OUTPUT_DIR = "/root/output"


def get_full_text(doc):
    """Extract all text from a docx document, joining paragraphs."""
    texts = []
    for para in doc.paragraphs:
        texts.append(para.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    texts.append(para.text)
    return "\n".join(texts)


@pytest.fixture(scope="module", autouse=True)
def run_script():
    """Run the merge script before tests."""
    ret = os.system("cd /root && python merge_fields.py")
    assert ret == 0, "merge_fields.py exited with non-zero status"


def test_output_files_exist():
    for i in range(1, 4):
        path = os.path.join(OUTPUT_DIR, f"merged_{i}.docx")
        assert os.path.exists(path), f"{path} does not exist"


def test_merged_1_name():
    doc = Document(os.path.join(OUTPUT_DIR, "merged_1.docx"))
    text = get_full_text(doc)
    assert "Alice Smith" in text, f"Expected 'Alice Smith' in merged_1.docx, got:\n{text}"


def test_merged_1_email():
    doc = Document(os.path.join(OUTPUT_DIR, "merged_1.docx"))
    text = get_full_text(doc)
    assert "alice@example.com" in text, f"Expected email in merged_1.docx, got:\n{text}"


def test_merged_2_ampersand():
    """Special character: ampersand must appear literally, not as &amp;"""
    doc = Document(os.path.join(OUTPUT_DIR, "merged_2.docx"))
    text = get_full_text(doc)
    assert "Bob & Carol" in text, f"Expected 'Bob & Carol' (literal &) in merged_2.docx, got:\n{text}"
    assert "&amp;" not in text, "Ampersand was HTML-escaped in merged_2.docx"


def test_merged_2_email():
    doc = Document(os.path.join(OUTPUT_DIR, "merged_2.docx"))
    text = get_full_text(doc)
    assert "bob@test.org" in text, f"Expected email in merged_2.docx, got:\n{text}"


def test_merged_3_quotes():
    """Special character: double quotes must appear literally."""
    doc = Document(os.path.join(OUTPUT_DIR, "merged_3.docx"))
    text = get_full_text(doc)
    assert 'Dave "The Man" Jones' in text, f"Expected name with quotes in merged_3.docx, got:\n{text}"


def test_merged_3_email():
    doc = Document(os.path.join(OUTPUT_DIR, "merged_3.docx"))
    text = get_full_text(doc)
    assert "dave@sample.net" in text, f"Expected email in merged_3.docx, got:\n{text}"


def test_unknown_placeholder_preserved():
    """Placeholders not in CSV must remain unchanged."""
    for i in range(1, 4):
        doc = Document(os.path.join(OUTPUT_DIR, f"merged_{i}.docx"))
        text = get_full_text(doc)
        assert "{{UNKNOWN}}" in text, (
            f"Expected '{{{{UNKNOWN}}}}' to remain in merged_{i}.docx, got:\n{text}"
        )


def test_empty_field_no_placeholder():
    """Empty CSV value: placeholder replaced with empty string (not visible)."""
    doc = Document(os.path.join(OUTPUT_DIR, "merged_3.docx"))
    text = get_full_text(doc)
    # NICKNAME is empty for row 3, so {{NICKNAME}} should not appear
    assert "{{NICKNAME}}" not in text, (
        f"Empty field placeholder '{{{{NICKNAME}}}}' should be replaced with '' in merged_3.docx"
    )


def test_negative_wrong_name_in_wrong_file():
    """Negative test: merged_1 should not contain Bob & Carol."""
    doc = Document(os.path.join(OUTPUT_DIR, "merged_1.docx"))
    text = get_full_text(doc)
    assert "Bob & Carol" not in text, "merged_1.docx should not contain 'Bob & Carol'"


def test_negative_placeholder_not_in_output_for_known_fields():
    """Negative test: known placeholders must be replaced, not left as-is."""
    doc = Document(os.path.join(OUTPUT_DIR, "merged_1.docx"))
    text = get_full_text(doc)
    assert "{{NAME}}" not in text, "{{NAME}} placeholder should have been replaced in merged_1.docx"
    assert "{{EMAIL}}" not in text, "{{EMAIL}} placeholder should have been replaced in merged_1.docx"


def test_output_count():
    """Exactly 3 merged files should be produced."""
    files = [f for f in os.listdir(OUTPUT_DIR) if f.startswith("merged_") and f.endswith(".docx")]
    assert len(files) == 3, f"Expected exactly 3 merged files, found {len(files)}: {files}"
