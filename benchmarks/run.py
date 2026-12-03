"""Reproduce the accuracy figures in the README.

    python benchmarks/run.py synthetic   # 71 synthetic documents, included
    python benchmarks/run.py receipts    # 150 real receipts, downloaded on first run

The real receipts are indices 000-149 of the ICDAR 2019 SROIE data, mirrored
under the MIT licence at github.com/zzzDavid/ICDAR-2019-SROIE. The layout
rules were developed on indices 150-349 only; keep it that way.
"""

import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from nuru_extract.extract import Extractor

RAW = "https://raw.githubusercontent.com/zzzDavid/ICDAR-2019-SROIE/master/data"
NAMES = {"company": "Merchant", "date": "Purchase Date", "total": "Amount Paid"}


def synthetic():
    with open(os.path.join(HERE, "synthetic.json"), encoding="utf-8") as handle:
        truth = json.load(handle)
    for name, expected in truth.items():
        yield os.path.join(HERE, "synthetic", name), expected["fields"], "document"


def receipts():
    folder = os.path.join(HERE, "data")
    os.makedirs(folder, exist_ok=True)
    for index in range(150):
        paths = {}
        for kind, ext in (("key", "json"), ("img", "jpg")):
            paths[ext] = os.path.join(folder, f"{index:03d}.{ext}")
            if not os.path.exists(paths[ext]):
                data = urllib.request.urlopen(f"{RAW}/{kind}/{index:03d}.{ext}", timeout=60).read()
                with open(paths[ext], "wb") as handle:
                    handle.write(data)
        with open(paths["json"], encoding="utf-8") as handle:
            key = json.load(handle)
        yield paths["jpg"], {label: key[name] for name, label in NAMES.items() if name in key}, "receipt"


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("synthetic", "receipts"):
        raise SystemExit(__doc__)
    extractor, score = Extractor(), {}
    for path, expected, kind in (synthetic if sys.argv[1] == "synthetic" else receipts)():
        row = extractor.extract(path, kind)
        got = {f["label"]: f["value"] for f in row["Fields"]}
        for label, want in expected.items():
            bucket = score.setdefault(label, [0, 0])
            bucket[0] += want.strip().casefold() == got.get(label, "").strip().casefold()
            bucket[1] += 1
    for label, (right, total) in sorted(score.items()):
        print(f"{label:<22} {right}/{total}")
    right, total = (sum(column) for column in zip(*score.values()))
    print(f"{'All fields (exact)':<22} {right}/{total} = {right / total:.0%}")


if __name__ == "__main__":
    main()
