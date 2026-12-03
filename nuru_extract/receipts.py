"""Layout rules that pick the shop name, date and total from a receipt's text."""

import re
import unicodedata

# Layout rules for photographed or scanned shop receipts (--receipts). The
# model was trained on tidy synthetic text and does badly on these.
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
DAY, MONTH = r"(?:0?[1-9]|[12]\d|3[01])", r"(?:0?[1-9]|1[0-2])"
# OCR often glues a time straight onto a date ("16/02/201812:04"), so a
# four-digit year may be followed by anything.
YEAR = r"(?:20\d\d|[0-3]\d(?=\d\d:)|[0-3]\d(?!\d))"
DATES = [re.compile(p, re.I) for p in (
    r"(?<!\d)20\d\d ?([-/.]) ?" + MONTH + r" ?\1 ?(?:0[1-9]|[12]\d|3[01]|[1-9](?!\d))",
    r"(?<!\d)" + DAY + r" ?([-/.]) ?" + MONTH + r" ?\1 ?" + YEAR,
    r"(?<!\d)" + DAY + r"[ /.-]?" + MONTHS + r"[ ,'/.-]*" + YEAR,
    r"\b" + MONTHS + r" \d{1,2},? 20\d\d",
)]
COMPACT_DATE = re.compile(r"(?<!\d)(?:20\d\d(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])|"
                          r"(?:0[1-9]|[12]\d|3[01])(?:0[1-9]|1[0-2])20\d\d)(?!\d)")
MONEY = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:,\d{3})+|\d{1,6}) ?\. ?\d\d(?!\d)")
LEGAL = re.compile(r"\b(?:sdn\.?\s*bhd|bhd|s/b|ltd|llc|inc|plc|gmbh|pty)\b\.?", re.I)
TRADE = re.compile(r"\b(?:enterprise|trading|restaurant|restoran|store|mart|market|pharmacy|"
                   r"bakery|cafe|hardware|supermarket|holdings|company|shop|kedai|centre|center)\b", re.I)
CONTINUATION = re.compile(r"^\(?\s*(?:co\b|\(?m\)|sdn\b|bhd\b|ltd\b|inc\b)", re.I)
NOT_NAME = re.compile(r"tax\s*invoice|^\W*(?:invoice|receipt|cash\s*(?:sales?|bill|receipt)|"
                      r"welcome|thank)|goods\s*sold|returnable|reg(?:istration)?\.?\s*no|gst\s*(?:id|reg|no)|"
                      r"^\W*tel\b", re.I)
REGISTRATION = re.compile(r"[(\[][^()\[\]]*\d{4,}[^()\[\]]*[)\]]?.*$|\s\d{5,}-?[A-Z]\b.*$")
ROUNDED_TOTAL = re.compile(r"rounded\s*total|total\s*rounded|round(?:ed|ing)\s*total|"
                           r"total\s*after\s*(?:adj|round)|amount\s*to\s*be\s*paid", re.I)
ROUNDING = re.compile(r"round", re.I)
FINAL_TOTAL = re.compile(r"grand\s*total|total\s*(?:am(?:ount|t)\s*)?payable|amount\s*(?:payable|due)|"
                         r"total\s*(?:amt\s*)?due|balance\s*due|net+\s*total|"
                         r"total\s*sales\s*\(?\s*inc|total\s*(?:rm\s*)?\(?\s*(?:gst\s*)?inc", re.I)
ANY_TOTAL = re.compile(r"total", re.I)
NOT_TOTAL = re.compile(r"sub\s*-?\s*total|total\s*(?:qty|quantity|item|disc|sav|tax|gst\b(?!\s*inc))|"
                       r"(?:tax|gst)\s*total|excl|discount|included\s*gst|included\s*in|gst\s*@\s*\d+%\s*incl|^\W*\(", re.I)
TENDER = re.compile(r"cash|change|tender", re.I)


def find_merchant(lines):
    head = [line for line in lines[:10] if not NOT_NAME.search(line)][:8]
    readable = [i for i, line in enumerate(head)
                if sum(c.isalpha() for c in line) >= max(4, len(line) // 2)]
    for wanted in (LEGAL, TRADE):
        hits = [i for i, line in enumerate(head) if wanted.search(line) and not MONEY.search(line)]
        if hits:
            index = hits[0]
            break
    else:
        if not readable:
            return ""
        index = readable[0]
    chosen = re.sub(r"^#\d+\s*", "", head[index])
    if index and (CONTINUATION.search(chosen) or TRADE.fullmatch(chosen.strip(" .&"))):
        chosen = head[index - 1] + " " + chosen
    chosen = re.sub(r"\b5/B\b", "S/B", re.sub(r"\bSON(?=\s+BHD\b)", "SDN", chosen))
    suffix = LEGAL.search(chosen)
    if suffix and re.match(r"\s*(?:[(\[|\-]|[\d .,]+$)", chosen[suffix.end():]):
        chosen = chosen[:suffix.end()]
    chosen = REGISTRATION.sub("", chosen)
    return chosen.strip(" \t|:;,'\"-_*~=<>—‘’")


def find_date(lines):
    preferred = [line for line in lines if "date" in line.lower()]
    for group in (preferred, lines):
        for line in group:
            for pattern in DATES:
                match = pattern.search(line)
                if match:
                    found = match.group(0)
                    return found.replace(" ", "") if match.re.groups else found
    for line in preferred:
        match = COMPACT_DATE.search(line)
        if match:
            return match.group(0)
    return ""


def amounts_in(line):
    return [a.replace(" ", "") for a in MONEY.findall(line)]


def as_number(amount):
    return float(amount.replace(",", ""))


def total_after_rounding(lines):
    """The first total printed just below a rounding adjustment is the one paid."""
    marks = [n for n, line in enumerate(lines) if ROUNDING.search(line)]
    for mark in reversed(marks):  # "Rounding RM 45.35": too big to be the adjustment
        amounts = amounts_in(lines[mark])
        if amounts and as_number(amounts[-1]) >= 1 and not NOT_TOTAL.search(lines[mark]):
            return amounts[-1]
    for mark in reversed(marks):
        for line in lines[mark + 1:mark + 3]:
            if (ANY_TOTAL.search(line) and not NOT_TOTAL.search(line) and not ROUNDING.search(line)
                    and not re.search(r"summary|\btax\b", line, re.I)):
                amounts = amounts_in(line)
                if len(amounts) == 1 and as_number(amounts[0]) > 0:
                    return amounts[0]
    return ""


def find_total(lines):
    paid = total_after_rounding(lines)
    if paid:
        return paid
    for wanted, skip in ((ROUNDED_TOTAL, None), (FINAL_TOTAL, NOT_TOTAL), (ANY_TOTAL, NOT_TOTAL)):
        found = []
        for number, line in enumerate(lines):
            if not wanted.search(line) or (skip and skip.search(line)):
                continue
            amounts = amounts_in(line)
            if not amounts:  # OCR often loses the decimal point: "42 50"
                split = re.search(r"(?<![\d.,])(\d{1,6}) (\d\d)\s*$", line)
                amounts = [split.group(1) + "." + split.group(2)] if split else []
            if (not amounts and number + 1 < len(lines) and not TENDER.search(lines[number + 1])
                    and not ROUNDING.search(lines[number + 1])):
                amounts = amounts_in(lines[number + 1])
            if amounts and as_number(amounts[-1]) > 0:
                found.append(amounts[-1])
        if found:
            return found[-1] if wanted is ROUNDED_TOTAL else max(found, key=as_number)
    amounts = [a for line in lines if not TENDER.search(line) for a in amounts_in(line)]
    return max(amounts, key=as_number, default="")


def receipt_fields(text):
    text = unicodedata.normalize("NFKC", text)
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return {"Merchant": find_merchant(lines), "Date": find_date(lines), "Total": find_total(lines)}
