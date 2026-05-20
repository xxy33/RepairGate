import json
import os
import pytest

FILLED_PDF_PATH = "/root/filled_form.pdf"
VALUES_JSON_PATH = "/root/values.json"


def get_pdf_field_values(pdf_path):
    """Extract AcroForm field values from a PDF using pypdf or pdfrw."""
    # Try pypdf first
    try:
        from pypdf import PdfReader
        reader = PdfReader(pdf_path)
        fields = reader.get_fields()
        if fields is None:
            return {}
        result = {}
        for key, field in fields.items():
            val = field.get("/V")
            if val is None:
                val = ""
            if hasattr(val, 'name') or hasattr(val, '__class__') and val.__class__.__name__ == 'NameObject':
                val = str(val).lstrip('/')
            else:
                val = str(val)
            result[key] = val
        return result
    except ImportError:
        pass

    # Try pdfrw
    try:
        import pdfrw
        template = pdfrw.PdfReader(pdf_path)
        result = {}
        if template.Root and template.Root.AcroForm and template.Root.AcroForm.Fields:
            for field in template.Root.AcroForm.Fields:
                key = field.T
                if key:
                    key = str(key).strip('()')
                    val = field.V
                    if val:
                        val = str(val).strip('()')
                    else:
                        val = ""
                    result[key] = val
        return result
    except ImportError:
        pass

    pytest.skip("Neither pypdf nor pdfrw is available to verify PDF fields.")


def test_filled_pdf_exists():
    """Check that the filled PDF file was created."""
    assert os.path.exists(FILLED_PDF_PATH), (
        f"Output file not found: {FILLED_PDF_PATH}"
    )


def test_filled_pdf_is_valid_pdf():
    """Check that the output file starts with the PDF magic bytes."""
    assert os.path.exists(FILLED_PDF_PATH), "Output file not found."
    with open(FILLED_PDF_PATH, "rb") as f:
        header = f.read(5)
    assert header == b"%PDF-", (
        f"File does not appear to be a valid PDF. Header bytes: {header!r}"
    )


def test_filled_pdf_not_empty():
    """Verify the output file has reasonable size (> 1KB)."""
    assert os.path.exists(FILLED_PDF_PATH), "Output file not found."
    size = os.path.getsize(FILLED_PDF_PATH)
    assert size > 1024, f"Output file suspiciously small: {size} bytes"


def test_filled_pdf_fields_match_values_json():
    """Check that all fields from values.json are present and correctly filled."""
    assert os.path.exists(FILLED_PDF_PATH), "Output file not found."
    assert os.path.exists(VALUES_JSON_PATH), "values.json not found."

    with open(VALUES_JSON_PATH, "r") as f:
        expected_values = json.load(f)

    pdf_fields = get_pdf_field_values(FILLED_PDF_PATH)

    for field_name, expected_value in expected_values.items():
        assert field_name in pdf_fields, (
            f"Field '{field_name}' not found in filled PDF. Available fields: {list(pdf_fields.keys())}"
        )
        actual_value = pdf_fields[field_name]
        assert actual_value == str(expected_value), (
            f"Field '{field_name}': expected '{expected_value}', got '{actual_value}'"
        )


def test_negative_wrong_output_file():
    """Negative test: blank_form.pdf should NOT equal filled_form.pdf (fields should differ)."""
    blank_path = "/root/blank_form.pdf"
    assert os.path.exists(FILLED_PDF_PATH), "Output file not found."
    assert os.path.exists(blank_path), "blank_form.pdf not found."

    # Read raw bytes - they must differ
    with open(blank_path, "rb") as f:
        blank_bytes = f.read()
    with open(FILLED_PDF_PATH, "rb") as f:
        filled_bytes = f.read()

    assert blank_bytes != filled_bytes, (
        "filled_form.pdf is identical to blank_form.pdf — fields were not filled."
    )


def test_negative_all_fields_not_empty():
    """Negative test: no expected field should have an empty value in the output."""
    assert os.path.exists(FILLED_PDF_PATH), "Output file not found."
    assert os.path.exists(VALUES_JSON_PATH), "values.json not found."

    with open(VALUES_JSON_PATH, "r") as f:
        expected_values = json.load(f)

    pdf_fields = get_pdf_field_values(FILLED_PDF_PATH)

    for field_name in expected_values:
        val = pdf_fields.get(field_name, "")
        assert val.strip() != "", (
            f"Field '{field_name}' is empty in filled_form.pdf — it should have been filled."
        )
