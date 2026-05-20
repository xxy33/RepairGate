# Build a Table of Contents from Heading Styles

## Overview
You are given a DOCX file at `/root/document.docx`. Your task is to extract all paragraphs that use **Heading 1** or **Heading 2** styles and produce a structured Table of Contents (TOC) as a JSON file.

## Input
- `/root/document.docx` — a Word document containing paragraphs styled with `Heading 1` and `Heading 2`.

## Output
Write a JSON file to `/root/toc.json` with the following structure:

```json
{
  "toc": [
    {"level": 1, "title": "<heading text>"},
    {"level": 2, "title": "<heading text>"},
    ...
  ]
}
```

### Rules
1. Only include paragraphs whose style name is exactly `"Heading 1"` or `"Heading 2"`.
2. `level` must be an integer: `1` for Heading 1, `2` for Heading 2.
3. `title` must be the stripped text content of the paragraph (no leading/trailing whitespace).
4. Preserve the **document order** of headings.
5. Do **not** include normal paragraphs, body text, or any other styles.

## Acceptance Criteria
- `/root/toc.json` exists and is valid JSON.
- The `toc` array contains exactly the headings in document order with correct `level` and `title` values.
- No extra keys beyond `"toc"` at the top level.

## Example
If the document contains:
- (Heading 1) Introduction
- (Heading 2) Background
- (Heading 1) Methods

Then `/root/toc.json` should be:
```json
{"toc": [{"level": 1, "title": "Introduction"}, {"level": 2, "title": "Background"}, {"level": 1, "title": "Methods"}]}
```

## Hints
- Use the `python-docx` library (`pip install python-docx`).
- Access paragraphs via `doc.paragraphs` and check `para.style.name`.
