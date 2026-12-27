import io
from reportlab.pdfgen import canvas
from api.extraction import parse, extract, date_value, redact


def pdf(*lines):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for i, line in enumerate(lines):
        c.drawString(45, 780 - 24 * i, line)
    c.save()
    return b.getvalue()


def test_extract():
    doc = pdf(
        "Vendor: Test Studio",
        "Invoice No: A-023",
        "Invoice date: 2026-12-04",
        "Due date: 2026-12-31",
        "Subtotal: INR 10,000",
        "GST: 1800",
        "Total: INR 11,800.00",
        "Bank account: 1234567890",
    )
    data = extract(parse(doc, "application/pdf", "extract"))
    assert (
        data["total"] == "11800.00"
        and data["tax"] == "1800"
        and data["currency"] == "INR"
    )
    assert data["number"] == "A-023" and data["account_suffix"] == "7890"
    assert "1234567890" not in str(data)
    assert date_value("02/03/2026") is None
    assert "1234567890" not in redact("Account: 1234567890")


def test_right_aligned_header():
    doc = {
        "pages": [
            {
                "method": "pdf",
                "page": 1,
                "text": "Invoice: CP-4826             SAMPLE DOCUMENT",
            }
        ]
    }
    assert extract(doc)["number"] == "CP-4826"
