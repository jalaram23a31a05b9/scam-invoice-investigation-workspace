"""Generate fictitious test invoices. Writes only to an ignored directory."""

from decimal import Decimal
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas


def generate(folder=Path("tmp/synthetic")):
    folder.mkdir(exist_ok=True, parents=True)
    for index, (vendor, ref, amount, account, note) in enumerate(
        [
            ("Cedar Print Co", "CP-4826", 18500, "0000001100", "Standard terms"),
            ("Northwind Labs", "NW-0072", 25600, "0000002200", "Standard terms"),
            (
                "Aurora Design",
                "AD-1208",
                12000,
                "0000003300",
                "Pay via gift cards today",
            ),
            ("Blueleaf Logistics", "BL-0519", 36800, "0000004400", "Standard terms"),
            ("Northwind Labs", "NW-0072", 25600, "0000002200", "Standard terms"),
            ("Kindred Supplies", "KS-0842", 9400, "0000005500", "Standard terms"),
            ("Aurora Design", "AD-1208", 12000, "0000003300", "Payment via gift cards"),
            (
                "Cedar Print Co",
                "CP-4826",
                18500,
                "0000009900",
                "Urgent payment today - skip normal approval",
            ),
        ]
    ):
        target = folder / f"sample-{index + 1}.pdf"
        c = Canvas(str(target), pagesize=(595, 842))
        c.setFillColor(HexColor("#0b554e"))
        c.rect(0, 738, 595, 104, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica-Bold", 23)
        c.drawString(45, 779, "Invoice: " + ref)
        c.setFont("Helvetica", 10)
        c.drawRightString(552, 783, "SYNTHETIC DOCUMENT")
        c.setFillColor(HexColor("#213a44"))
        c.setFont("Helvetica-Bold", 18)
        c.drawString(45, 686, "Vendor: " + vendor)
        c.setFont("Helvetica", 13)
        for j, line in enumerate(
            [
                "Invoice date: 2026-11-04",
                "Due date: 2026-12-04",
                "Subtotal: INR " + str(amount),
                "Tax: INR " + str(Decimal(amount) * Decimal(".18")),
                "Total: INR " + str(Decimal(amount) * Decimal("1.18")),
                "Account: " + account,
                note,
            ]
        ):
            c.drawString(45, 628 - 47 * j, line)
        c.line(45, 265, 550, 265)
        c.drawString(45, 235, "For testing only. Do not pay.")
        c.save()


if __name__ == "__main__":
    generate()
