"""Fetch Nuru from one pinned commit, verify every file, then run it.

Takes the same arguments as the nuru command. Run it with `python -I` from the
private environment described in SKILL.md.
"""

import hashlib
import os
import sys
import urllib.request

REPO = "https://raw.githubusercontent.com/iranziresponse/nuru-extract"
COMMIT = "9dadabf9ee515b09b50cbe94d3bc3637d1c48d9e"
FILES = {
    "nuru_extract/__init__.py":
        "dc05837d255e1444dd12b7919f780962a8cc474a248e32c411c77cbecc8723d5",
    "nuru_extract/__main__.py":
        "6d8b7d7846a845059d7a3107143f11131f63c5511d669b44085b15ec5e3d2279",
    "nuru_extract/cli.py":
        "d65eeee3185abe7886b260528444deb5b6f8447d69f372490d8813379467d918",
    "nuru_extract/engine/__init__.py":
        "57eebf92bdd82bd508b96c49c51c8445071e5d02a41ff9eb6b18ef549a78f868",
    "nuru_extract/engine/model.py":
        "469e0ea36533c4f27ab4d0d15c182b6d550d4f0bcc33c6dd66ad1539aa0c1715",
    "nuru_extract/engine/tokenizer.py":
        "4ccd8cd1c3e062e138bee1c1fbc938b725b0fd47e1f17db417c81f5dc0feba8c",
    "nuru_extract/engine/vocab.json":
        "779a0779589822d761b6f9044c231ef8afb88cd8aac4d37223d18ca14af16a35",
    "nuru_extract/engine/weights.npz":
        "ce3e9e8173057ef707c6309808a7d86556d35a09bc0d974422c7023b0579cc1f",
    "nuru_extract/excel.py":
        "22d432821ac35862d5e9a595c2bce4e12436e5075a4ecbbda2f6f0118081e4d6",
    "nuru_extract/extract.py":
        "cd7792efd3b47d51e1e7151d34c91b60067ca0852172a87f207208e8aa6a3bb1",
    "nuru_extract/reader.py":
        "2394c1fbeb285c30eacc705c86eb27603f17506ef0432f2fa2c3094afb25f48a",
    "nuru_extract/receipts.py":
        "a77afea9d402eeef8b26b654e75cbc9e6d9e18b21f65b6e7c4aec80d52be4e6f",
}
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "nuru-skill", COMMIT)


def matches(data, expected):
    return hashlib.sha256(data).hexdigest() == expected


def fetch():
    for name, expected in FILES.items():
        target = os.path.join(CACHE, *name.split("/"))
        if os.path.isfile(target):
            with open(target, "rb") as handle:
                if matches(handle.read(), expected):
                    continue
        with urllib.request.urlopen(f"{REPO}/{COMMIT}/{name}", timeout=60) as response:
            data = response.read()
        if not matches(data, expected):
            raise SystemExit(f"Stopped: {name} did not match its expected checksum.")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target + ".part", "wb") as handle:
            handle.write(data)
        os.replace(target + ".part", target)


def main():
    sys.dont_write_bytecode = True
    fetch()
    sys.path.insert(0, CACHE)
    from nuru_extract.cli import main as nuru

    nuru(sys.argv[1:])


if __name__ == "__main__":
    main()
