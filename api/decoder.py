"""Untrusted bytes are parsed in a separate process without application secrets."""

import io, sys, subprocess, tempfile, json, os, resource
from pathlib import Path
from PIL import Image, ImageOps
from pypdf import PdfReader


def run(*args):
    return subprocess.run(
        args, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=24
    ).stdout


def decode(data, media, mode, page):
    resource.setrlimit(resource.RLIMIT_AS, (512 * 2**20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 2**20,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 32))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "input"
        path.write_bytes(data)
        links = []
        pdf = media == "application/pdf"
        if pdf:
            if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
                raise ValueError
            doc = PdfReader(path, strict=True)
            if doc.is_encrypted or not 1 <= len(doc.pages) <= 10:
                raise ValueError
            root = doc.root_object
            if any(
                key in root
                for key in ("/OpenAction", "/AA", "/AcroForm", "/Collection")
            ):
                raise ValueError
            names = root.get("/Names", {})
            if names and any(
                k in names.get_object() for k in ("/EmbeddedFiles", "/JavaScript")
            ):
                raise ValueError
            pages = len(doc.pages)
            for n, p in enumerate(doc.pages, 1):
                if "/AA" in p or not (
                    0 < p.mediabox.width <= 2400 and 0 < p.mediabox.height <= 2400
                ):
                    raise ValueError
                for annotation in p.get("/Annots", []):
                    a = annotation.get_object()
                    if a.get("/Subtype") != "/Link" or "/AA" in a:
                        raise ValueError
                    if "/A" in a:
                        action = a["/A"]
                        if action.get("/S") != "/URI" or "/Next" in action:
                            raise ValueError
                        uri = str(action.get("/URI", ""))
                        if not uri.startswith(("https://", "http://", "mailto:")):
                            raise ValueError
                        links.append([n, uri[:1024]])
        else:
            im = Image.open(io.BytesIO(data))
            if (
                im.format != {"image/png": "PNG", "image/jpeg": "JPEG"}[media]
                or im.width * im.height > 12_000_000
                or getattr(im, "n_frames", 1) != 1
            ):
                raise ValueError
            im.verify()
            im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
            im.thumbnail((2200, 2200))
            im.save(path, format="PNG")
            pages = 1
        if mode == "validate":
            return json.dumps({"pages": pages}).encode()
        if not 1 <= page <= pages:
            raise ValueError
        results = []
        for n in [page] if mode == "preview" else range(1, pages + 1):
            text = ""
            if pdf and mode != "preview":
                text = (
                    run("pdftotext", "-f", str(n), "-l", str(n), "-layout", path, "-")
                    .decode("utf-8", "replace")
                    .strip()
                )
            method = "pdf"
            if sum(ch.isalnum() for ch in text) < 30 or mode == "preview":
                png = path
                if pdf:
                    run(
                        "pdftoppm",
                        "-f",
                        str(n),
                        "-l",
                        str(n),
                        "-singlefile",
                        "-scale-to",
                        "1950",
                        "-png",
                        path,
                        Path(directory) / "page",
                    )
                    png = Path(directory) / "page.png"
                if mode == "preview":
                    return png.read_bytes()
                text = (
                    run("tesseract", png, "stdout", "-l", "eng", "--psm", "6")
                    .decode("utf-8", "replace")
                    .strip()
                )
                method = "ocr"
            results.append(
                dict(page=n, method=method, text=text.replace("\x00", "")[:20000])
            )
        return json.dumps({"pages": results, "links": links}).encode()


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(
            decode(sys.stdin.buffer.read(), sys.argv[1], sys.argv[2], int(sys.argv[3]))
        )
    except Exception:
        sys.exit(2)
