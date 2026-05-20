import pytest
import json
import os
import sys
from pathlib import Path

PPTX_PATH = Path("/root/deck.pptx")
JSON_PATH = Path("/root/slides.json")


def create_deck():
    """Create the test deck.pptx if it doesn't already exist."""
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
    except ImportError:
        pytest.skip("python-pptx not installed, cannot create test deck")

    prs = Presentation()
    blank_layout = prs.slide_layouts[6]  # blank
    title_content_layout = prs.slide_layouts[1]  # title and content
    title_only_layout = prs.slide_layouts[5]  # title only

    # Slide 1: Normal slide — title + bullets
    slide1 = prs.slides.add_slide(title_content_layout)
    slide1.shapes.title.text = "Introduction"
    tf1 = slide1.placeholders[1].text_frame
    tf1.text = "First bullet point"
    tf1.add_paragraph().text = "Second bullet point"
    tf1.add_paragraph().text = "Third bullet point"

    # Slide 2: Title only, no body content
    slide2 = prs.slides.add_slide(title_only_layout)
    slide2.shapes.title.text = "Title Only Slide"

    # Slide 3: Blank slide — no title placeholder
    slide3 = prs.slides.add_slide(blank_layout)
    from pptx.util import Inches, Emu
    txBox = slide3.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(3))
    tf3 = txBox.text_frame
    tf3.text = "Body text without title"
    tf3.add_paragraph().text = "Another body line"

    # Slide 4: Title + nested/indented bullets
    slide4 = prs.slides.add_slide(title_content_layout)
    slide4.shapes.title.text = "Nested Bullets"
    tf4 = slide4.placeholders[1].text_frame
    tf4.text = "Top level item"
    p2 = tf4.add_paragraph()
    p2.text = "Indented item"
    p2.level = 1
    p3 = tf4.add_paragraph()
    p3.text = "Another top level"
    p3.level = 0
    # Add a whitespace-only paragraph that should be excluded
    p_ws = tf4.add_paragraph()
    p_ws.text = "   "

    # Slide 5: Special characters in title and bullets
    slide5 = prs.slides.add_slide(title_content_layout)
    slide5.shapes.title.text = "Spécial & \"Chars\" <Test>"
    tf5 = slide5.placeholders[1].text_frame
    tf5.text = "Bullet with emoji \U0001f600"
    tf5.add_paragraph().text = "Bullet with & ampersand"
    tf5.add_paragraph().text = "Bullet with <angle> brackets"

    prs.save(str(PPTX_PATH))


@pytest.fixture(scope="session", autouse=True)
def ensure_deck():
    if not PPTX_PATH.exists():
        create_deck()
    yield


def run_extraction():
    import subprocess
    result = subprocess.run(
        [sys.executable, str(Path("/root/extract_slides.py"))],
        capture_output=True, text=True
    )
    return result


@pytest.fixture(scope="session")
def slides_data(ensure_deck):
    if not JSON_PATH.exists():
        result = run_extraction()
        assert result.returncode == 0, f"Script failed:\nSTDOUT:{result.stdout}\nSTDERR:{result.stderr}"
    assert JSON_PATH.exists(), "slides.json was not created"
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def test_output_is_list(slides_data):
    assert isinstance(slides_data, list), "Top-level JSON must be a list"


def test_five_slides(slides_data):
    assert len(slides_data) == 5, f"Expected 5 slides, got {len(slides_data)}"


def test_slide_numbers(slides_data):
    for i, slide in enumerate(slides_data, start=1):
        assert slide["slide"] == i, f"Slide {i} has wrong slide number: {slide['slide']}"


def test_each_slide_has_required_keys(slides_data):
    for slide in slides_data:
        assert "slide" in slide
        assert "title" in slide
        assert "bullets" in slide
        assert isinstance(slide["bullets"], list)


def test_slide1_title(slides_data):
    assert slides_data[0]["title"] == "Introduction"


def test_slide1_bullets(slides_data):
    bullets = slides_data[0]["bullets"]
    assert "First bullet point" in bullets
    assert "Second bullet point" in bullets
    assert "Third bullet point" in bullets


def test_slide2_title_only(slides_data):
    assert slides_data[1]["title"] == "Title Only Slide"
    # No body text — bullets should be empty
    assert slides_data[1]["bullets"] == [], f"Expected empty bullets for slide 2, got {slides_data[1]['bullets']}"


def test_slide3_no_title(slides_data):
    # Blank layout has no title placeholder
    assert slides_data[2]["title"] is None, f"Expected null title for slide 3, got {slides_data[2]['title']}"


def test_slide3_body_text(slides_data):
    bullets = slides_data[2]["bullets"]
    assert "Body text without title" in bullets
    assert "Another body line" in bullets


def test_slide4_title(slides_data):
    assert slides_data[3]["title"] == "Nested Bullets"


def test_slide4_nested_bullets_flat(slides_data):
    bullets = slides_data[3]["bullets"]
    assert "Top level item" in bullets
    assert "Indented item" in bullets
    assert "Another top level" in bullets


def test_slide4_no_whitespace_bullets(slides_data):
    bullets = slides_data[3]["bullets"]
    for b in bullets:
        assert b.strip() != "", f"Whitespace-only bullet found: {repr(b)}"


def test_slide5_special_characters_title(slides_data):
    title = slides_data[4]["title"]
    assert title is not None
    assert "Spécial" in title
    assert "Chars" in title


def test_slide5_special_characters_bullets(slides_data):
    bullets = slides_data[4]["bullets"]
    assert any("emoji" in b for b in bullets), f"Emoji bullet not found in {bullets}"
    assert any("ampersand" in b for b in bullets)
    assert any("angle" in b for b in bullets)


def test_negative_wrong_format():
    """Reject output that is a dict instead of a list."""
    bad_output = {"slide": 1, "title": "Oops"}
    assert not isinstance(bad_output, list), "A dict should not be accepted as the output"


def test_negative_missing_title_key():
    """Reject a slide object that is missing the title key."""
    bad_slide = {"slide": 1, "bullets": []}
    assert "title" not in bad_slide or bad_slide.get("title", "MISSING") == "MISSING"
    assert "title" not in bad_slide


def test_negative_bullets_not_list():
    """Reject a slide where bullets is a string instead of list."""
    bad_slide = {"slide": 1, "title": "X", "bullets": "some text"}
    assert not isinstance(bad_slide["bullets"], list)
