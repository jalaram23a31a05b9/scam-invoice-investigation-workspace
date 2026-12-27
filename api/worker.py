"""Bounded durable consumer. Every job commits only under the current lease."""

import logging, time, json
from uuid import uuid4
from datetime import timedelta
from types import SimpleNamespace
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from .models import (
    Invoice,
    Analysis,
    Indicator,
    Job,
    Vendor,
    File,
    Revision,
    Baseline,
    Audit,
    Notification,
    now,
    Member,
)
from .db import Session, scope
from .extraction import extract, norm, parse
from .storage import fetch
from .risk import evaluate, policy
from . import ai


def claim():
    with Session.begin() as db:
        j = db.scalar(
            select(Job)
            .where(Job.ready <= now())
            .order_by(Job.ready, Job.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if not j:
            return None
        scope(db, j.workspace_id)
        inv = db.get(Invoice, j.invoice_id)
        if not inv or inv.revision != j.version:
            db.delete(j)
            return None
        j.attempts += 1
        j.lease = uuid4()
        j.ready = now() + timedelta(minutes=5)
        inv.status = "processing"
        return j


def process(j):
    with Session.begin() as db:
        scope(db, j.workspace_id)
        i = db.get(Invoice, j.invoice_id)
        file = db.get(File, i.file_id)
        r = db.scalar(
            select(Revision).where(
                Revision.invoice_id == i.id, Revision.version == j.version
            )
        )
    doc = parse(fetch(file), file.media, "extract")
    f = r.fields if r else extract(doc)
    with Session.begin() as db:
        scope(db, j.workspace_id)
        inv = db.get(Invoice, j.invoice_id)
        if inv.revision != j.version:
            return
        if not r:
            db.add(
                Revision(
                    workspace_id=j.workspace_id,
                    invoice_id=inv.id,
                    version=j.version,
                    actor=inv.actor,
                    fields=f,
                    reason="Extracted from original",
                )
            )
        actor = db.scalar(
            select(Member).where(
                Member.workspace_id == inv.workspace_id, Member.user_id == inv.actor
            )
        )
        if not actor:
            raise HTTPException(403, "Uploader no longer has workspace access.")
        inv.number = norm(f["number"]) if f.get("number") else None
        inv.amount = f.get("total")
        inv.currency = f.get("currency")
        inv.vendor_id = None
        baseline = duplicate = None
        history = []
        if f.get("vendor"):
            normalized = norm(f["vendor"])
            db.execute(
                insert(Vendor)
                .values(
                    name=f["vendor"],
                    normalized=normalized,
                    workspace_id=inv.workspace_id,
                )
                .on_conflict_do_nothing(index_elements=["workspace_id", "normalized"])
            )
            vendor = db.scalar(
                select(Vendor).where(Vendor.normalized == normalized).with_for_update()
            )
            inv.vendor_id = vendor.id
            prior = (
                Invoice.vendor_id == vendor.id,
                Invoice.id != inv.id,
                Invoice.created_at < inv.created_at,
                Invoice.status == "analyzed",
            )
            b = db.scalar(
                select(Baseline)
                .where(Baseline.vendor_id == vendor.id)
                .order_by(Baseline.created_at.desc())
            )
            if b:
                baseline = b.details | {"source": f"Baseline {str(b.id)[:8]}"}
            if inv.number:
                duplicate = db.scalar(
                    select(Invoice.id)
                    .where(*prior, Invoice.number == inv.number)
                    .order_by(Invoice.created_at)
                )
            rows = db.execute(
                select(Invoice.number, Invoice.amount)
                .where(
                    *prior, Invoice.accepted.is_(True), Invoice.currency == inv.currency
                )
                .order_by(Invoice.created_at.desc())
                .limit(50)
            )
            seen = set()
            for number, amt in rows:
                if (
                    number
                    and number not in seen
                    and number != inv.number
                    and amt is not None
                ):
                    history.append(amt)
                    seen.add(number)
                if len(history) == 5:
                    break
        score, band, hits = evaluate(f, baseline, duplicate, history)
        a = Analysis(
            workspace_id=inv.workspace_id,
            invoice_id=inv.id,
            score=score,
            band=band,
            version=j.version,
            policy=policy["version"],
            assessment={},
        )
        ctx = SimpleNamespace(db=db, wid=inv.workspace_id)
        excerpts = []
        for p in doc["pages"]:
            source = f"{str(inv.id)[:8]} · Page {p['page']}"
            for idx in range(0, min(len(p["text"]), 6000), 850):
                ai.chunk(ctx, source, p["text"][idx : idx + 850], j.version, iid=inv.id)
        for h in hits:
            ai.chunk(
                ctx,
                str(inv.id)[:8] + " · " + h["code"],
                h["explanation"],
                j.version,
                iid=inv.id,
            )
        facts = ai.observations(inv, f, a, hits)
        if hits:
            facts = facts[: len(hits) + 1]
        # Only allowlisted field observations leave the application during automatic analysis.
        a.assessment = (
            ai.language_model("Summarize the main review concerns.", facts, excerpts)
            if score is not None
            else {"status": "insufficient_evidence"}
        )
        job = db.scalar(
            select(Job).where(Job.id == j.id, Job.lease == j.lease).with_for_update()
        )
        if not job:
            db.rollback()
            return
        db.add(a)
        db.flush()
        db.add_all(
            [
                Indicator(analysis_id=a.id, workspace_id=inv.workspace_id, **h)
                for h in hits
            ]
        )
        inv.status = "analyzed" if score is not None else "needs_review"
        inv.error = None
        body = "Invoice analyzed · " + band if band else "Confirm the extracted fields"
        db.add(
            Notification(
                workspace_id=inv.workspace_id,
                actor=inv.actor,
                invoice_id=inv.id,
                body=body,
            )
        )
        db.add(
            Audit(
                workspace_id=inv.workspace_id,
                actor=inv.actor,
                action=body,
                target=inv.id,
            )
        )
        db.delete(job)


def once():
    j = claim()
    if not j:
        return False
    try:
        process(j)
    except Exception as err:
        logging.error(json.dumps({"job": str(j.id), "error": type(err).__name__}))
        with Session.begin() as db:
            scope(db, j.workspace_id)
            job = db.scalar(
                select(Job)
                .where(Job.id == j.id, Job.lease == j.lease)
                .with_for_update()
            )
            if not job:
                return True
            inv = db.get(Invoice, j.invoice_id)
            if job.attempts >= 3 or isinstance(err, HTTPException):
                inv.status = "failed"
                inv.error = "Processing failed. Check the file and retry."
                db.delete(job)
            else:
                inv.status = "queued"
                job.ready = now() + timedelta(seconds=2**job.attempts)
    return True


def run():
    while True:
        try:
            if not once():
                time.sleep(2)
        except Exception as err:
            logging.error(json.dumps({"worker": type(err).__name__}))
            time.sleep(5)


if __name__ == "__main__":
    run()
