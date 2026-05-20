# Task: Redact Specified Text Spans in a PDF

You are given a plain-text file (simulating extracted PDF text content) and a JSON redaction specification. Your job is to produce a redacted version of the text where specified spans are replaced with black-bar placeholders.

## Input Files

1. **`/root/document.txt`** — A plain-text document (one line per paragraph).
2. **`/root/redactions.json`** — A JSON array of redaction objects. Each object has:
   - `"paragraph"` (int, 0-indexed): which paragraph line to redact from.
   - `"start"` (int): character offset within that paragraph where redaction begins.
   - `"end"` (int): character offset where redaction ends (exclusive).
   - `"label"` (str): a label describing what is redacted (e.g. `"SSN"`, `"NAME"`).

## Task

Write a Python script at **`/root/redact.py`** that:

1. Reads `/root/document.txt` and `/root/redactions.json`.
2. For each redaction, replaces the specified character span in the specified paragraph with `[REDACTED:<label>]` (e.g. `[REDACTED:SSN]`).
3. Multiple redactions on the same paragraph must all be applied correctly (handle overlapping offsets carefully — process spans from right to left within each paragraph to preserve offsets).
4. Writes the fully-redacted text to **`/root/redacted_document.txt`**, preserving all paragraph line breaks.

## Output Format

- `/root/redacted_document.txt`: Plain text, one paragraph per line, same number of lines as the input, with redacted spans replaced by `[REDACTED:<label>]`.

## Acceptance Criteria

- Every specified span is replaced with the correct `[REDACTED:<label>]` token.
- Non-redacted text is preserved exactly.
- Lines with no redactions are unchanged.
- The output file has exactly the same number of lines as the input.
