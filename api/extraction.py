import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import HTTPException

MAX = 10 * 1024 * 1024


def parse(data, media, mode="validate", page=1):
    try:
        out = subprocess.run(
            [
                sys.executable,
                "-I",
                str(Path(__file__).with_name("decoder.py")),
                media,
                mode,
                str(page),
            ],
            input=data,
            capture_output=True,
            timeout=120 if mode == "extract" else 25,
            check=True,
            env={
                "PATH": os.environ["PATH"],
                "OMP_THREAD_LIMIT": "1",
                "LANG": "C.UTF-8",
            },
        ).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise HTTPException(
            422,
            "Unreadable, active, encrypted or oversized document. Try a flat PDF or image.",
        )
    return out if mode == "preview" else json.loads(out)


def validate(upload):
    ext = Path(upload.filename or "").suffix.lower()
    media = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".pdf": "application/pdf",
    }.get(ext)
    if not media or media != upload.content_type:
        raise HTTPException(415, "Choose a PDF, JPG or PNG with matching file type.")
    data = upload.file.read(MAX + 1)
    if len(data) > MAX:
        raise HTTPException(413, "Upload a file up to 10 MiB.")
    if not data:
        raise HTTPException(422, "The file is empty.")
    parse(data, media)
    return data, media


def norm(value):
    return " ".join(unicodedata.normalize("NFKC", value).strip().casefold().split())


def money(value):
    value = value.replace(",", "").strip()
    if not re.fullmatch(r"\d{1,14}(?:\.\d{1,4})?", value):
        return None
    try:
        return str(Decimal(value))
    except InvalidOperation:
        return None


def date_value(value):
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            dt = datetime.strptime(value.strip(), fmt)
            if (
                fmt not in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y")
                and dt.day <= 12
                and dt.day != dt.month
            ):
                return None
            return dt.date().isoformat()
        except ValueError:
            pass


def account(value):
    cleaned = re.sub(r"[ -]", "", value).upper()
    if not re.fullmatch("[A-Z0-9]{6,34}", cleaned):
        return {}
    return {
        "account_suffix": cleaned[-4:],
        "account_match": hmac.new(
            os.environ["DATA_KEY"].encode(), cleaned.encode(), hashlib.sha256
        ).hexdigest(),
    }


def redact(text):
    text = re.sub(r"[\w.+-]+@[\w.-]+", "[email]", text)
    text = re.sub(
        r"(?i)(?:bank account|account|a/c|iban|acct|upi(?: id)?)\b[^\n]*",
        "[payment details]",
        text,
    )
    text = re.sub(r"(?<!\d)(?:\d[ -]?){7,}", "[number] ", text)
    return re.sub(r"https?://\S+", "[link]", text)[:4000]


def extract(doc):
    fields = {
        "pages": len(doc["pages"]),
        "sources": {},
        "methods": [p["method"] for p in doc["pages"]],
    }
    expressions = {
        "vendor": r"^(?:vendor|supplier|from|seller|billed by)\s*[:\-]\s*(.{2,150})$",
        "vendor_id": r"^(?:gstin|vat id|vendor id|tax id)\s*[:#-]?\s*([a-z0-9-]{4,40})",
        "number": r"^(?:tax )?(?:invoice|inv)\b\s*(?:number|no\.?|id|#)?\s*[:#-]?\s*((?!date\b)[a-z0-9][\w./-]{0,78})$",
        "date": r"^(?:issue date|invoice date|date|issued)\s*[:\-]?\s*(.+)$",
        "due": r"^(?:due date|payment due|due)\s*[:\-]?\s*(.+)$",
        "email": r"([\w.+-]+@[\w.-]+\.\w{2,})",
        "account": r"(?:bank account|account|a/c|iban|acct)\s*(?:no\.?|number|#)?\s*[:#-]?\s*([A-Z0-9][A-Z0-9 -]{5,39})$",
        "payment_method": r"^(?:payment method|payment mode|pay via)\s*[:\-]?\s*(.{2,80})$",
    }
    for name, pat in {
        "total": "grand total|total due|total amount|invoice total|amount due|balance due|total",
        "tax": "gst|tax|vat|igst|total tax",
        "subtotal": "sub ?total|net amount",
        "shipping": "shipping|delivery",
        "discount": "discount",
    }.items():
        expressions[name] = (
            rf"^(?:{pat})(?:\s*\(?\d+(?:\.\d+)?%\)?)?\s*[:=]?\s*(?:rs\.?|inr|usd|eur|gbp|\$|£|€|₹)?\s*([\d,.]+)$"
        )
    conflicts = set()

    def assign(name, value, page):
        if value is None:
            return
        if name in fields and fields[name] != value:
            conflicts.add(name)
            return
        fields[name] = value
        fields["sources"][name] = page

    for p in doc["pages"]:
        page = p["page"]
        if re.search(r"tax inclusive|inclusive of (?:gst|tax|vat)", p["text"], re.I):
            fields["tax_inclusive"] = True
        for raw in p["text"].splitlines():
            # Headers often pair the invoice identifier with a distant right-hand label.
            if re.match(r"^\s*(tax )?(invoice|inv)\b", raw, re.I):
                raw = re.split(r"(?<=[a-zA-Z0-9]) {4,}", raw.strip(), maxsplit=1)[0]
            line = " ".join(raw.split())
            for cur in re.findall(r"\b(?:INR|USD|EUR|GBP)\b|₹|£|€|\bRs\.", line, re.I):
                assign(
                    "currency",
                    {"₹": "INR", "£": "GBP", "€": "EUR", "RS.": "INR"}.get(
                        cur.upper(), cur.upper()
                    ),
                    page,
                )
            for name, expr in expressions.items():
                match = re.search(expr, line, re.I)
                if not match:
                    continue
                v = match.group(1).strip()
                if name in ("date", "due"):
                    v = date_value(v)
                if name in ("total", "tax", "subtotal", "shipping", "discount"):
                    v = money(v)
                if name == "account":
                    for k, value in account(v).items():
                        assign(k, value, page)
                else:
                    assign(name, v, page)
            if re.search(r"urgently|immediate|urgent|today|right now", line, re.I) and re.search(
                r"skip|bypass|without approval|do not call", line, re.I
            ):
                assign("urgent", True, page)
            if re.search(r"pay|payment|send|transfer", line, re.I) and re.search(
                r"gift cards?|bitcoin|crypto|usdt", line, re.I
            ):
                assign("unusual", True, page)
        urls = {urlsplit(x).hostname for x in re.findall(r"https?://[^\s]+", p["text"])}
        targets = {
            urlsplit(x).hostname
            for n, x in doc.get("links", [])
            if n == page and x.startswith("http")
        }
        if len(urls) == len(targets) == 1 and urls != targets:
            assign("link_mismatch", True, page)
    for key in conflicts:
        fields.pop(key, None)
    fields["ambiguous"] = sorted(conflicts)
    return fields
