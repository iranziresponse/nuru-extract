"""Turn one file into a row of fields.

Documents (invoices, receipts, statements with clear labels) go through the
NumPy classifier. Shop receipts (photos, by default) take the shop name,
date and total from layout rules instead.
"""

import os

from .engine.model import ID2LABEL, TokenClassifier, build_char_context_windows, build_context_windows
from .engine.tokenizer import Vocabulary, char_ngram_matrix, tokenize
from .reader import IMAGE_TYPES, read_text
from .receipts import receipt_fields

ENGINE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine")
CONFIDENCE_THRESHOLD = 0.70
KINDS = ("auto", "receipt", "document")

TYPE_FIELD_CONFIG = {
    "Invoice": [
        ("Vendor", "Supplier Name"),
        ("Date", "Transaction Date"),
        ("Total", "Total Amount Due"),
        ("Tax", "Tax Value (VAT/GST)"),
    ],
    "Receipt": [
        ("Merchant", "Merchant"),
        ("Date", "Purchase Date"),
        ("Total", "Amount Paid"),
        ("PaymentMethod", "Payment Method"),
    ],
    "Statement": [
        ("Account", "Account Name"),
        ("Period", "Statement Period"),
        ("Balance", "Closing Balance"),
    ],
}

# Entity-name fields (Vendor/Merchant/Account) are weak signals for type:
# an unfamiliar name's span can get mislabeled as the wrong entity kind
# (an out-of-vocabulary "X & Y" name can read as either a company or a
# merchant), and the model has no way to tell from that name alone. Tax,
# Balance/Period, and PaymentMethod don't have that problem: their VALUES
# only ever appear in one document kind's training data, so if the model
# found one at all, it's much stronger evidence than a name-based guess.
# Strong indicators are checked first and win outright; name-based ones
# are only a tiebreaker when nothing decisive fired.
_STRONG_TYPE_INDICATORS = [
    ("Statement", {"Balance", "Period"}),
    ("Receipt", {"PaymentMethod"}),
    ("Invoice", {"Tax"}),
]
_WEAK_TYPE_INDICATORS = [
    ("Receipt", {"Merchant"}),
    ("Statement", {"Account"}),
    ("Invoice", {"Vendor"}),
]

TYPE_INFERENCE_CONFIDENCE_FLOOR = 0.60


def infer_document_type(entity_confidences, floor=TYPE_INFERENCE_CONFIDENCE_FLOOR):
    """Pick a document kind from the entities the model found, but only
    the ones it actually found with some conviction, and weighted so an
    ambiguous entity-name guess can't outvote a structurally unambiguous
    field. `entity_confidences` maps entity key -> list of confidences for
    every span of that entity in the document.

    Two real failure modes drove this design, both found by evaluating
    against held-out documents rather than assumed:
      1. An out-of-vocabulary name embeds as <UNK>, and the untrained
         <UNK> embedding produces near-coin-flip predictions; the floor
         below stops a low-confidence guess from counting as evidence.
      2. Even a *confident* wrong guess is possible: "Harrow & Finch Legal
         Services" pattern-matched training's merchant names ("Marlowe &
         Finch Booksellers") well enough to tag as Merchant at 0.95
         confidence, while a correctly-detected Tax field (impossible on
         a receipt or statement in training) sat right next to it,
         unused. Checking the structurally-unambiguous fields
         (Tax/Balance-Period/PaymentMethod) first, before ever consulting
         a name field, fixes this without needing the name guess to stop
         happening at all."""
    confident_entities = {
        key for key, confs in entity_confidences.items()
        if confs and max(confs) >= floor
    }
    for type_name, indicators in _STRONG_TYPE_INDICATORS:
        if confident_entities & indicators:
            return type_name
    for type_name, indicators in _WEAK_TYPE_INDICATORS:
        if confident_entities & indicators:
            return type_name
    return "Invoice"


def decode_entities(tokens, pred_labels, confidences):
    """Turn a per-token BIO prediction into {entity: [values]} spans, plus
    the matching per-span confidence (the weakest token in a span, since a
    multi-token span is only as trustworthy as its shakiest token).

    Generic over whatever entity types the label set defines (B-Vendor,
    B-Merchant, B-Account, ...) rather than hardcoding one field, so it
    doesn't need to change as document kinds are added."""
    fields = {}
    confs = {}
    span_entity = None
    span_tokens, span_confs = [], []

    def flush_span():
        if span_entity and span_tokens:
            fields.setdefault(span_entity, []).append(" ".join(span_tokens))
            confs.setdefault(span_entity, []).append(min(span_confs))
        span_tokens.clear()
        span_confs.clear()

    for tok, label, conf in zip(tokens, pred_labels, confidences):
        if label.startswith("B-"):
            flush_span()
            span_entity = label[2:]
            span_tokens.append(tok)
            span_confs.append(conf)
        elif label.startswith("I-") and label[2:] == span_entity:
            span_tokens.append(tok)
            span_confs.append(conf)
        else:
            flush_span()
            span_entity = None
    flush_span()
    return fields, confs


class Extractor:
    def __init__(self, threshold=CONFIDENCE_THRESHOLD):
        self.threshold = threshold
        self.vocab = Vocabulary.load(os.path.join(ENGINE_DIR, "vocab.json"))
        self.model = TokenClassifier.load_weights(os.path.join(ENGINE_DIR, "weights.npz"))

    def classify(self, text):
        """Run the model over text: (entity values, entity confidences)."""
        tokens = tokenize(text)
        if not tokens:
            return {}, {}
        windows = build_context_windows(self.vocab.encode(tokens), self.model.window)
        characters = build_char_context_windows(char_ngram_matrix(tokens), self.model.window)
        predicted, confidences = self.model.predict_with_confidence(windows, characters)
        return decode_entities(tokens, [ID2LABEL[i] for i in predicted], confidences)

    def extract(self, path, kind="auto"):
        """Never raises for a bad file: it becomes a row marked as an error."""
        name = os.path.basename(path)
        if kind == "auto":  # photos are nearly always receipts; PDFs are documents
            kind = "receipt" if path.lower().endswith(IMAGE_TYPES) else "document"
        try:
            text, used_ocr = read_text(path)
            if not text.strip():
                return error_row(name, "No readable text was found in this file.")
            values, confidences = self.classify(text)
        except ImportError:
            raise
        except Exception:
            return error_row(name, "This file couldn't be read. It may be damaged or unsupported.")

        doc_type = "Receipt" if kind == "receipt" else infer_document_type(confidences)
        ruled = receipt_fields(text) if kind == "receipt" else {}
        fields = []
        for key, label in TYPE_FIELD_CONFIG[doc_type]:
            if key in ruled:
                fields.append({"key": key, "label": label, "value": ruled[key],
                               "confidence": None, "by_rule": True})
            else:
                found, scores = values.get(key), confidences.get(key)
                fields.append({"key": key, "label": label, "value": found[0] if found else "",
                               "confidence": float(scores[0]) if scores else None})
        missing = [f["label"] for f in fields if not f["value"]]
        unsure = [f["label"] for f in fields
                  if f["value"] and not f.get("by_rule") and f["confidence"] < self.threshold]
        notes = []
        if ruled:
            notes.append("Name, date and total were found by layout rules: check them against the receipt")
        elif used_ocr:
            notes.append("Read from pixels: check everything against the original")
        if missing:
            notes.append("Couldn't find: " + ", ".join(missing))
        if unsure:
            notes.append("Worth a second look: " + ", ".join(unsure))
        return {"File": name, "Type": doc_type, "Fields": fields, "Error": False,
                "Notes": " · ".join(notes), "NeedsReview": bool(notes)}


def error_row(name, note):
    return {"File": name, "Type": None, "Fields": [], "Error": True, "Notes": note, "NeedsReview": True}
