# Task: Programmatically Fill a PDF Form

## Overview
You are given a blank PDF form (`/root/blank_form.pdf`) and a JSON file (`/root/values.json`) containing field values. Your task is to fill the PDF form fields with the values from the JSON file and save the result to `/root/filled_form.pdf`.

## Input Files
- `/root/blank_form.pdf` — A PDF with fillable form fields (AcroForm fields): `first_name`, `last_name`, `email`, `phone`, `date_of_birth`, `city`
- `/root/values.json` — A JSON object mapping field names to their desired string values

## What to Do
1. Read `/root/values.json` to get the field name → value mapping.
2. Fill each corresponding form field in `/root/blank_form.pdf` with the given value.
3. Write the filled PDF to `/root/filled_form.pdf`.

## Acceptance Criteria
- `/root/filled_form.pdf` must exist.
- All fields listed in `values.json` must be filled with the correct values in the output PDF.
- The output must be a valid PDF file (starts with `%PDF`).
- You may use any available Python library such as `pypdf`, `pdfrw`, `fillpdf`, or `pypdftk`. A recommended approach is to use the `pypdf` library (version 3+) or `pdfrw`.

## Example `values.json`
```json
{
  "first_name": "Alice",
  "last_name": "Smith",
  "email": "alice@example.com",
  "phone": "555-1234",
  "date_of_birth": "1990-06-15",
  "city": "Springfield"
}
```

## Output
Save the filled PDF to `/root/filled_form.pdf`.