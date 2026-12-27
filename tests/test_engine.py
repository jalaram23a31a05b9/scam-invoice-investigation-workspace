from decimal import Decimal
import pytest
from api import ai
from api.risk import evaluate
from api.worker import once
from api.models import Invoice
from api.db import Session, scope
from test_extraction import pdf
from uuid import UUID

BASE = dict(
    vendor="Sample", currency="INR", number="ABC", total="100", date="2026-04-02"
)


def test_score():
    assert evaluate(BASE)[0] == 0
    assert evaluate(
        BASE | dict(urgent=True, account_match="b"), dict(account_match="a"), "earlier"
    )[:2] == (80, "Critical")
    assert (
        evaluate(
            BASE | dict(email="a@x", vendor_id="1"), dict(email="a@y", vendor_id="2")
        )[0]
        == 20
    )
    assert evaluate(BASE | dict(tax="9.99", subtotal="90.00"))[0] == 0
    assert (
        evaluate(
            BASE
            | dict(due="2025-04-01", unusual=True, urgent=True, link_mismatch=True),
            history=[Decimal("20")] * 5,
        )[0]
        == 65
    )
    assert evaluate(BASE | dict(methods=["ocr"]))[0] is None
    assert evaluate(BASE | dict(tax="0", subtotal="90"))[0] == 20


def test_model(monkeypatch):
    monkeypatch.setenv("LLM_URL", "http://localhost:11434")

    class Reply:
        def raise_for_status(self):
            return self

        def json(self):
            return {"message": {"content": self.answer}}

    r = Reply()
    monkeypatch.setattr(ai.httpx, "post", lambda *a, **kw: r)
    facts = [{"text": "The total is 100.", "source": "Page 1"}]
    r.answer = '{"order":["S1"],"focus":"details"}'
    assert ai.language_model("total", facts, [])["claims"] == facts
    for r.answer in ('{"order":["S9"],"focus":"payment"}', '{"score":0}', "bad JSON"):
        assert ai.language_model("total", facts, [])["status"] == "unavailable"


def test_worker(client, new_user):
    _, h, u = new_user()
    data = pdf(
        "Vendor: Sample Studio",
        "Invoice: INV-82",
        "Total INR 100",
        "Invoice date: 2026-02-10",
    )
    r = client.post(
        "/api/v1/invoices",
        headers=h,
        files={"file": ("a.pdf", data, "application/pdf")},
    )
    assert r.is_success, r.text
    for _ in range(20):
        if not once():
            break
    with Session() as db:
        scope(db, u["workspace_id"])
        i = db.get(Invoice, UUID(r.json()["id"]))
        assert i.status == "analyzed" and i.results[0].score == 0
