from test_extraction import pdf
from api.worker import once
from pypdf import PdfReader
from io import BytesIO
import os


def test_investigate(client, new_user):
    _, h, u = new_user()
    _, outsider, _ = new_user()

    def req(method, path, code=200, headers=h, **kw):
        response = client.request(method, "/api/v1/" + path, headers=headers, **kw)
        assert response.status_code == code, (path, response.text[:250])
        return (
            response.json()
            if code < 400 and "json" in response.headers["content-type"]
            else response.content
        )

    def upload(acct, note):
        data = pdf(
            "Vendor: Paper Studio",
            "Invoice No: PS-012",
            "Invoice date: 2026-01-01",
            "Total: INR 1500",
            "Account: " + acct,
            note,
        )
        uid = req(
            "POST",
            "invoices",
            202,
            files={"file": ("sample.pdf", data, "application/pdf")},
        )["id"]
        while once():
            pass
        return req("GET", "invoices/" + uid)

    a = upload("9988997799", "Payment due in 30 days")
    assert a["score"] == 0
    req("POST", "invoices/" + a["id"] + "/baseline")
    b = upload("8855885566", "Urgent: bypass approval today")
    assert b["score"] == 80 and b["band"] == "Critical", b
    ids = [a["id"], b["id"]]
    assert len(req("GET", "invoices?band=Critical")) == 1
    assert req("GET", "vendors")[0]["flagged"] == 1
    assert (
        req("GET", "vendors/" + b["vendor_id"])["reference"]["account_suffix"] == "7799"
    )
    k = req(
        "POST", "investigations", 201, json={"title": "Check reissue", "invoices": ids}
    )
    case = "investigations/" + k["id"]
    req("GET", case, 404, headers=outsider)
    req("POST", case + "/notes", json={"body": "Confirm by phone"})
    req(
        "POST",
        case + "/evidence",
        files={"file": ("proof.pdf", pdf("Supporting evidence"), "application/pdf")},
    )
    data = req("GET", case)
    assert len(data["evidence"]) == 1 and len(data["notes"]) == 3
    req(
        "PATCH",
        case,
        412,
        json={"status": "investigating", "version": 1, "reason": "Started"},
    )
    req(
        "PATCH",
        case,
        json={
            "status": "investigating",
            "version": data["version"],
            "reason": "Research",
        },
    )
    dash = req("GET", "dashboard")
    assert [dash[k] for k in ("analyzed", "suspicious", "pending", "high")] == [
        2,
        1,
        1,
        1,
    ]
    assert req("GET", "dashboard", headers=outsider)["analyzed"] == 0
    conv = req(
        "POST",
        "conversations",
        json={"invoices": ids, "question": "Compare these invoices"},
    )
    assert "differs" in conv["answer"]
    if os.getenv("LLM_URL"):
        assert conv["status"] == "available"
    req("GET", "conversations/" + conv["id"], 404, headers=outsider)
    assert len(req("GET", "conversations/" + conv["id"])) == 2
    assert (
        req(
            "POST",
            "conversations",
            json={"case_id": k["id"], "question": "Is the bank verified?"},
        )["status"]
        == "insufficient_evidence"
    )
    report = req("POST", case + "/reports")
    path = "files/" + report["file_id"] + "/download"
    raw = req("GET", path)
    text = " ".join(p.extract_text() for p in PdfReader(BytesIO(raw)).pages)
    assert "Critical" in text and "8855885566" not in text
    req("GET", path, 404, headers=outsider)
    req(
        "PATCH",
        case,
        json={
            "status": "closed",
            "version": data["version"] + 1,
            "reason": "Escalated",
        },
    )
    assert req("GET", "dashboard")["high"] == 0
    req(
        "POST",
        "invoices/" + b["id"] + "/revisions",
        202,
        json={"version": 1, "fields": {"number": "PS-123"}, "reason": "Reviewed"},
    )
    while once():
        pass
    updated = req("GET", "invoices/" + b["id"])
    assert updated["score"] == 50 and len(updated["history"]) == 2
