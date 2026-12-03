"""Command line: files in, one Excel workbook out.

Prints only file numbers, types and counts, never extracted values, so an AI
agent running this does not receive the document contents.
"""

import argparse
import glob
import json
import os

from .excel import write_excel
from .extract import CONFIDENCE_THRESHOLD, KINDS, Extractor


def expand(patterns):
    paths = []
    for pattern in patterns:
        if os.path.exists(pattern):
            paths.append(pattern)
        else:
            paths.extend(sorted(glob.glob(pattern)) or [pattern])
    return paths


def summarize(number, row, threshold):
    fields = row["Fields"]
    found = [f for f in fields if f["value"]]
    unsure = [f for f in found if f.get("by_rule") or f["confidence"] < threshold]
    return {"file": number, "type": row["Type"], "fields_found": len(found),
            "fields_missing": len(fields) - len(found), "fields_to_check": len(unsure),
            "could_not_read": row["Error"], "needs_review": row["NeedsReview"]}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="nuru", description="Receipts, invoices and statements to Excel.")
    parser.add_argument("files", nargs="+", help="PDF, PNG, JPEG or WebP files.")
    parser.add_argument("--output", default="nuru.xlsx")
    parser.add_argument("--kind", choices=KINDS, default="auto",
                        help="auto treats photos as receipts and PDFs as documents (default).")
    parser.add_argument("--confidence-threshold", type=float, default=CONFIDENCE_THRESHOLD)
    parser.add_argument("--force", action="store_true", help="Replace an existing output file.")
    args = parser.parse_args(argv)

    if not args.output.lower().endswith(".xlsx"):
        raise SystemExit("--output must end in .xlsx")
    if os.path.exists(args.output) and not args.force:
        raise SystemExit(args.output + " already exists. Choose another name or pass --force.")
    paths = expand(args.files)
    missing = [p for p in paths if not os.path.isfile(p)]
    if missing:
        raise SystemExit("Not found: " + ", ".join(missing))

    extractor = Extractor(args.confidence_threshold)
    rows = [extractor.extract(path, args.kind) for path in paths]
    write_excel(rows, args.output, args.confidence_threshold)
    print(json.dumps({"output": os.path.abspath(args.output),
                      "files": [summarize(n, row, args.confidence_threshold)
                                for n, row in enumerate(rows, start=1)]}, indent=2))


if __name__ == "__main__":
    main()
