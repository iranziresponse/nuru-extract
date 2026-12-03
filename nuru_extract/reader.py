"""Get text out of a file: a PDF's own text if it has any, otherwise read
the pixels with RapidOCR, whose models ship inside the package and run on
this machine. Nothing is uploaded."""

import pdfplumber
from PIL import Image, ImageOps

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp")

_engine = None


def join_lines(boxes):
    """Rebuild printed rows from the reader's separate text boxes
    (x0, y0, x1, y1, text, ...), so a label and its amount share a line."""
    rows = []
    for box in sorted(boxes, key=lambda b: (b[1] + b[3]) / 2):
        middle, height = (box[1] + box[3]) / 2, box[3] - box[1]
        for row in reversed(rows[-4:]):
            near = min(row, key=lambda b: abs(b[0] - box[0]))
            if abs((near[1] + near[3]) / 2 - middle) < 0.5 * min(height, near[3] - near[1]):
                row.append(box)
                break
        else:
            rows.append([box])
    return "\n".join(" ".join(b[4] for b in sorted(row, key=lambda b: b[0])) for row in rows)


def read_pixels(image):
    """Read a photo or scanned page, returning its printed rows as text."""
    global _engine
    import numpy
    if _engine is None:
        from rapidocr import RapidOCR
        _engine = RapidOCR(params={"Global.log_level": "error"})
    upright = ImageOps.exif_transpose(image).convert("RGB")  # phone photos store rotation
    result = _engine(numpy.array(upright)[:, :, ::-1])
    if result.txts is None:
        return ""
    boxes = [(min(p[0] for p in quad), min(p[1] for p in quad),
              max(p[0] for p in quad), max(p[1] for p in quad), text)
             for quad, text in zip(result.boxes, result.txts)]
    return join_lines(boxes)


def read_text(path):
    """Return (text, used_ocr). Raises if the file cannot be opened."""
    if path.lower().endswith(IMAGE_TYPES):
        with Image.open(path) as image:
            return read_pixels(image), True
    with pdfplumber.open(path) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        if text.strip():
            return text, False
        pages = [read_pixels(page.to_image(resolution=200).original) for page in pdf.pages]
    return "\n".join(pages), True
