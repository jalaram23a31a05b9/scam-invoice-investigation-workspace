from api.auth import secret
import jwt
from api.models import Job, Analysis
from api.db import Session, scope
from api.worker import claim, process, once
from sqlalchemy import select, func
from test_extraction import pdf
from uuid import UUID


def test_invalid_session_tokens(client, new_user):
    _, h, u = new_user()
    payload = jwt.decode(
        h["Authorization"].split()[-1], secret, algorithms=["HS256"], audience="web"
    )
    for field, bad in [("exp", 1), ("aud", "wrong"), ("iss", "other")]:
        forged = jwt.encode(payload | {field: bad}, secret, algorithm="HS256")
        assert (
            client.get(
                "/api/v1/me", headers={"Authorization": "Bearer " + forged}
            ).status_code
            == 401
        )


def test_replay_and_permission(client, new_user):
    while once():
        pass
    _, h, u = new_user()
    sample = pdf(
        "Vendor: Sample Studio",
        "Invoice: AX-21",
        "Total INR 999",
        "Invoice date: 2026-02-10",
    )
    files = {"file": ("sample.pdf", sample, "application/pdf")}
    uid = client.post("/api/v1/invoices", headers=h, files=files).json()["id"]
    job = claim()
    assert str(job.invoice_id) == uid
    process(job)
    with Session() as db:
        scope(db, u["workspace_id"])
        assert (
            db.scalar(
                select(func.count(Analysis.id)).where(Analysis.invoice_id == UUID(uid))
            )
            == 1
        )
        assert db.get(Job, job.id) is None
    second, other, _ = new_user()
    client.post(
        "/api/v1/members", headers=h, json={"email": second["email"], "role": "viewer"}
    )
    other["X-Workspace"] = u["workspace_id"]
    assert (
        client.get("/api/v1/invoices/" + uid + "/preview", headers=other).status_code
        == 403
    )
    assert (
        client.post("/api/v1/invoices", headers=other, files=files).status_code == 403
    )
    assert client.get("/api/v1/invoices?q=%25%27", headers=h).json() == []
