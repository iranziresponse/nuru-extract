import json
import os

import openpyxl
import pytest

from nuru_extract.cli import main
from nuru_extract.excel import write_excel
from nuru_extract.receipts import receipt_fields

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")


def sample(name):
    return os.path.join(SAMPLES, name)


def test_rounded_total_beats_subtotal_and_cash():
    fields = receipt_fields("ACME TRADING SDN BHD (123456-X)\nDate: 18/03/201811:23\n"
                            "Sub Total 42.48\nRounding Adj 0.02\nTotal 42.50\nCASH 50.00")
    assert fields == {"Merchant": "ACME TRADING SDN BHD", "Date": "18/03/2018", "Total": "42.50"}


def test_documents_and_photo_end_to_end(tmp_path, capsys):
    output = str(tmp_path / "out.xlsx")
    main([sample("invoice.pdf"), sample("statement.pdf"), sample("receipt-photo.png"), "--output", output])
    report = json.loads(capsys.readouterr().out)
    assert [f["type"] for f in report["files"]] == ["Invoice", "Statement", "Receipt"]
    sheet = openpyxl.load_workbook(output)["Records"]
    photo = [cell.value for cell in sheet[8]]
    assert "BLUE HERON TRADING SDN BHD" in photo
    assert "14/03/2026" in photo
    assert 36.4 in photo


def test_values_are_never_printed(tmp_path, capsys):
    main([sample("invoice.pdf"), "--output", str(tmp_path / "out.xlsx")])
    assert "Fairview" not in capsys.readouterr().out


def test_unreadable_file_becomes_an_error_row(tmp_path, capsys):
    broken = tmp_path / "broken.pdf"
    broken.write_text("not a pdf")
    main([str(broken), "--output", str(tmp_path / "out.xlsx")])
    assert json.loads(capsys.readouterr().out)["files"][0]["could_not_read"] is True


def test_existing_output_is_not_overwritten(tmp_path):
    output = tmp_path / "out.xlsx"
    output.write_text("keep")
    with pytest.raises(SystemExit):
        main([sample("invoice.pdf"), "--output", str(output)])
    assert output.read_text() == "keep"


def test_hostile_text_stays_plain_text(tmp_path):
    output = str(tmp_path / "out.xlsx")
    field = {"key": "Vendor", "label": "Supplier Name", "value": "=1+1\x01", "confidence": 0.9}
    write_excel([{"File": "a.pdf", "Type": "Invoice", "Fields": [field], "Error": False,
                  "Notes": "", "NeedsReview": False}], output)
    cell = openpyxl.load_workbook(output)["Records"]["D6"]
    assert (cell.value, cell.data_type) == ("'=1+1", "s")
