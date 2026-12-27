import io
import subprocess

import pytest
from PIL import Image
from test_extraction import pdf

from api.extraction import extract, parse
from api.risk import evaluate


@pytest.mark.parametrize("ext", ["png", "jpeg"])
def test_ocr(ext):
    src = pdf("Vendor: Example Studio", "Invoice: 4826", "Total: INR 3750.00")
    png = subprocess.run(
        ["pdftoppm", "-r", "180", "-png", "-singlefile", "-"],
        input=src,
        capture_output=True,
        check=True,
    ).stdout
    im = Image.open(io.BytesIO(png))
    buf = io.BytesIO()
    im.save(buf, format=ext.upper(), quality=95)
    fields = extract(parse(buf.getvalue(), "image/" + ext, "extract"))
    assert fields["total"] == "3750.00" and fields["number"] == "4826"
    assert evaluate(fields)[0] is None
