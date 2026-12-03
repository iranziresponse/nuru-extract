---
name: nuru-local-invoice-extract
description: Turns receipts, invoices and statements (PDF or photo) into an Excel file on your own machine, without the document text entering the chat. Values to double-check are highlighted, and every value still needs checking.
---

# Nuru: receipts, invoices and statements to Excel

Use this when the user wants fields from receipts, invoices or financial
statements put into a spreadsheet and would rather the document contents were
not read into the conversation.

## What it does

1. Reads PDF, PNG, JPEG and WebP files on the user's machine.
2. Picks invoice fields (supplier, date, total, tax), receipt fields (shop, date, total, payment method) or statement fields (account name, period, closing balance).
3. Writes one Excel workbook, highlighting values a person needs to check.
4. Reports back only file numbers, types and counts, so extracted values stay in the file.

## Accuracy: tell the user before the first run

- Clearly labelled digital documents (71 synthetic test files): 98% of fields right.
- Real photographed receipts (150 from the public SROIE benchmark of Malaysian shops): 87% of fields exactly right. Shop name 81%, date 95%, total 86%.
- The receipt rules were written using other receipts from that same collection, so expect lower accuracy on other countries and layouts. Payment method was not measured.
- There is no real-world measurement for invoices or statements.

Every value must be checked against the source document. Do not rely on the
output for accounting, tax or payment decisions without that check.

## Privacy rules for you, the agent

- Do not open, read, OCR or summarise the input documents or the output workbook.
- If the user asks you to look at values, first tell them that doing so sends those values to the model provider, and wait for their agreement.
- Never delete or move the user's source documents.

## Network access

Setup installs Python packages from the package index (the environment takes
about 450 MB, mostly for reading photos; the reader's models are inside the
`rapidocr` package). The first run of the script downloads Nuru's program and
model files from one pinned commit of the author's public GitHub repository,
`iranziresponse/nuru-extract`, and verifies each SHA-256 before use. The script
sends nothing about the user's documents anywhere.

## Steps

### 1. Confirm

Tell the user the accuracy limits and network access above, and ask before
installing anything.

### 2. Set up a private environment (first time only)

Requires Python 3.10 or newer.

```
python3 -m venv ~/.cache/nuru-skill/venv
~/.cache/nuru-skill/venv/bin/pip install "numpy>=1.26,<3" "pdfplumber>=0.11,<0.12" "openpyxl>=3.1,<4" "Pillow>=10" "rapidocr>=3.10,<3.11" "onnxruntime>=1.20,<2"
```

On Windows the interpreter is `~/.cache/nuru-skill/venv/Scripts/python.exe`.
No separate OCR program is needed.

### 3. Run

Fetch `scripts/run_nuru.py` from this skill, save it unchanged to a temporary
file, and run it with the environment's Python:

```
~/.cache/nuru-skill/venv/bin/python -I <temporary-script> invoice.pdf receipt.jpg --output nuru-records.xlsx
```

Photos are treated as shop receipts and PDFs as documents. If the user says a
PDF is a scanned receipt, add `--kind receipt`; if a photo is an invoice or
statement, add `--kind document`. The setting applies to every file in that
run, so run mixed cases separately.

It refuses to overwrite an existing workbook unless given `--force`.
`--confidence-threshold` (default 0.70) sets what gets flagged.
Remove the temporary script afterwards.

### 4. Report

From the printed JSON, tell the user where the workbook is, how many files were
read, which ones could not be read, and which need review. Remind them to check
every value against the original.
