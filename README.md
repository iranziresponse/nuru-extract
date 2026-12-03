# Nuru

**Receipts, invoices and statements to Excel, on your own machine.**

Give Nuru PDFs or photos. You get one Excel workbook, with the values you
should double-check highlighted. Your documents are not uploaded anywhere.

## Try it

Python 3.10 or newer. The install is about 450 MB, mostly for reading photos.

```
git clone https://github.com/iranziresponse/nuru-extract
cd nuru-extract
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/nuru samples/invoice.pdf samples/statement.pdf samples/receipt-photo.png --output records.xlsx
```

The samples are made-up documents. On Windows use `.venv\Scripts\` in place of
`.venv/bin/`.

## What you get

| Document | Fields |
|---|---|
| Invoice | supplier, date, total, tax |
| Receipt | shop, date, total, payment method |
| Statement | account name, period, closing balance |

Photos are treated as shop receipts and PDFs as documents. Use
`--kind receipt` for a scanned receipt saved as PDF, or `--kind document` for a
photographed invoice or statement.

## How accurate it is

A field counts as right only if it matches the answer exactly.

| Test | Fields right |
|---|---|
| 71 synthetic, clearly labelled digital documents | 255 of 261 (98%) |
| 150 photographed shop receipts (public SROIE data, Malaysia) | 393 of 450 (87%) |
| of which shop name | 122 of 150 (81%) |
| of which date | 142 of 150 (95%) |
| of which total | 129 of 150 (86%) |

Reproduce both:

```
.venv/bin/python benchmarks/run.py synthetic
.venv/bin/python benchmarks/run.py receipts
```

Read the limits before relying on it:

- The receipt rules were written using other receipts from the same SROIE
  collection. Expect lower accuracy on other countries and layouts.
- Accuracy on real invoices and statements has not been measured. The
  synthetic score shows the pipeline works on clear layouts, not how it does on
  yours.
- Payment method on receipts has not been measured.
- Receipt values come from layout rules without a confidence score, so they are
  always highlighted for you to check.

**Check every value against the original** before using it for accounting, tax
or payments.

## How it works

1. A PDF's own text is read directly. Photos and scans are read with the
   open-source [RapidOCR](https://github.com/RapidAI/RapidOCR), whose models
   install with the package.
2. A small token classifier, written and trained from scratch in NumPy, picks
   the fields in documents.
3. For shop receipts, layout rules pick the shop name, date and total.

The command prints only file numbers, types and counts. Extracted values go
into the workbook and nowhere else, so an AI agent can run Nuru for you without
your document contents entering the chat.

## Use it from your AI agent

Nuru is listed as a free skill on
[Agensi](https://www.agensi.io/skills/nuru-local-receipt-and-invoice-to-excel).

## Need it to fit your documents?

If it misses fields on your receipts or invoices, or you want it inside your
own product, [open an issue](https://github.com/iranziresponse/nuru-extract/issues).
Please do not attach real documents: they are public. Describe the layout or
use a made-up copy.

## Author

Built by [Response Iranzi](https://iranzi.spriteteam.com).

## Licence

Free for your own personal or internal business use. Redistributing or selling
it needs permission. See [LICENSE](LICENSE).
