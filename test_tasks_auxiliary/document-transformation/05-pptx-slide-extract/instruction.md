# Extract Slide Titles and Bullet Points to JSON

You are given a PowerPoint file at `/root/deck.pptx` containing 5 slides.

Write a Python script at `/root/extract_slides.py` that reads the presentation and writes a JSON file at `/root/slides.json`.

## Output Format

The output must be a JSON array with one object per slide, in slide order. Each object must have:

- `"slide"`: integer slide number (1-based)
- `"title"`: string title of the slide, or `null` if the slide has no title placeholder or the title text is empty
- `"bullets"`: a flat list of strings — all text runs from non-title text frames, one string per paragraph that has non-whitespace content. Preserve the text content but strip leading/trailing whitespace from each paragraph.

Edge cases to handle:
- A slide with no title placeholder → `"title": null`
- A slide whose title placeholder is present but empty → `"title": null`
- A slide with no body text → `"bullets": []`
- Nested/indented bullets should be included as flat strings (just their text content)
- Paragraphs that are entirely whitespace should be excluded from bullets

## Example Output Structure

```json
[
  {"slide": 1, "title": "Introduction", "bullets": ["Point A", "Point B"]},
  {"slide": 2, "title": null, "bullets": ["Only body text"]},
  ...
]
```

## Requirements

- Install `python-pptx` if needed (`pip install python-pptx`)
- Read `/root/deck.pptx`
- Write the JSON array to `/root/slides.json` with UTF-8 encoding
- The JSON must be valid and match the spec above
