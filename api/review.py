from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from .auth import writer, current, owner
from .models import Invoice, Revision, Vendor, Baseline, Analysis, Indicator, Job
from .extraction import norm, date_value, account, money

router = APIRouter(prefix="/api/v1")


def page(db, stmt, offset, limit):
    return db.execute(stmt.offset(offset).limit(limit)).mappings().all()


def fields_for(c, i):
    return (
        c.db.scalar(
            select(Revision.fields).where(
                Revision.invoice_id == i.id, Revision.version == i.revision
            )
        )
        or {}
    )


def latest(c, i):
    return c.db.scalar(
        c.query(Analysis).where(
            Analysis.invoice_id == i.id, Analysis.version == i.revision
        )
    )


def flags(c, a):
    if not a:
        return []
    return [
        dict(
            code=h.code,
            action=h.action,
            points=h.points,
            explanation=h.explanation,
            sources=h.sources,
        )
        for h in c.db.scalars(
            c.query(Indicator)
            .where(Indicator.analysis_id == a.id)
            .order_by(Indicator.points.desc())
        )
    ]


def compact():
    return (
        select(
            Invoice.id,
            Invoice.created_at,
            Invoice.number,
            Invoice.amount,
            Invoice.currency,
            Invoice.status,
            Invoice.revision,
            Invoice.vendor_id,
            Vendor.name.label("vendor"),
            Analysis.band,
            Analysis.score,
        )
        .select_from(Invoice)
        .outerjoin(Vendor, Vendor.id == Invoice.vendor_id)
        .outerjoin(
            Analysis,
            (Analysis.invoice_id == Invoice.id)
            & (Analysis.version == Invoice.revision),
        )
    )


@router.get("/invoices")
def invoices(
    flagged: bool = False,
    q: str = Query("", max_length=100),
    band: Literal["Low", "Medium", "High", "Critical", "Unscored"] | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    vendor_id: UUID | None = None,
    c=Depends(current),
):
    stmt = compact().where(Invoice.workspace_id == c.wid)
    if flagged:
        stmt = stmt.where(Analysis.score >= 25)
    if vendor_id:
        stmt = stmt.where(Invoice.vendor_id == vendor_id)
    if q:
        stmt = stmt.where(
            or_(
                Vendor.normalized.contains(norm(q), autoescape=True),
                Invoice.number.contains(norm(q), autoescape=True),
            )
        )
    if band:
        stmt = stmt.where(
            Analysis.band.is_(None) if band == "Unscored" else Analysis.band == band
        )
    return page(
        c.db, stmt.order_by(Invoice.created_at.desc(), Invoice.id), offset, limit
    )


@router.get("/invoices/{iid}")
def detail(iid: UUID, c=Depends(current)):
    i = c.obj(Invoice, iid)
    f = fields_for(c, i).copy()
    f.pop("account_match", None)
    if c.role == "viewer":
        f.pop("email", None)
        f.pop("vendor_id", None)
    a = latest(c, i)
    v = c.obj(Vendor, i.vendor_id) if i.vendor_id else None
    return dict(
        id=i.id,
        file_id=i.file_id,
        created_at=i.created_at,
        revision=i.revision,
        fields=f,
        vendor_id=i.vendor_id,
        vendor=v.name if v else None,
        status=i.status,
        error=i.error,
        score=a.score if a else None,
        band=a.band if a else None,
        indicators=flags(c, a),
        assessment=a.assessment if a else {},
        accepted=i.accepted,
        history=c.db.execute(
            select(Analysis.version, Analysis.band, Analysis.score, Analysis.created_at)
            .where(Analysis.invoice_id == iid)
            .order_by(Analysis.version.desc())
        )
        .mappings()
        .all(),
    )


class Correction(BaseModel):
    version: int = Field(ge=1)
    reason: str = Field(min_length=3, max_length=500, pattern=r"\S")
    fields: dict[str, str] = Field(max_length=15)


@router.post("/invoices/{iid}/revisions", status_code=202)
def correct(iid: UUID, data: Correction, c=Depends(writer)):
    i = c.obj(Invoice, iid, True)
    if i.revision != data.version or i.status not in ("analyzed", "needs_review"):
        raise HTTPException(409, "Refresh this invoice before correcting it.")
    f = fields_for(c, i).copy()
    if not f:
        raise HTTPException(409, "No extraction to review.")
    for k, v in data.fields.items():
        v = v.strip()
        if (
            k
            not in {
                "number",
                "vendor",
                "currency",
                "total",
                "tax",
                "subtotal",
                "discount",
                "shipping",
                "date",
                "due",
                "email",
                "account",
                "vendor_id",
                "payment_method",
            }
            or len(v) > 90
        ):
            raise HTTPException(422, "Unknown or oversized field.")
        if not v:
            if k == "account":
                continue
            f.pop(k, None)
            continue
        if k in ("subtotal", "total", "tax", "discount", "shipping"):
            v = money(v)
        if k in ("date", "due"):
            v = date_value(v)
        if k == "currency" and v not in ("INR", "USD", "GBP", "EUR"):
            v = None
        if k == "email" and ("@" not in v or "." not in v.split("@")[-1]):
            v = None
        if not v:
            raise HTTPException(422, "Invalid value for " + k)
        if k == "account":
            if not account(v):
                raise HTTPException(422, "Invalid account format.")
            f.update(account(v))
            k = "account_suffix"
        else:
            f[k] = v
        f["sources"][k] = "reviewed"
        f["ambiguous"] = [x for x in f.get("ambiguous", []) if x != k]
    if not all(f.get(k) for k in ("vendor", "total", "currency")):
        raise HTTPException(422, "Confirm vendor, total and currency.")
    f["confirmed"] = True
    i.revision += 1
    i.status = "queued"
    i.accepted = False
    c.db.add(
        Revision(
            workspace_id=c.wid,
            actor=c.uid,
            invoice_id=i.id,
            version=i.revision,
            reason=data.reason,
            fields=f,
        )
    )
    c.db.add(Job(workspace_id=c.wid, invoice_id=i.id, version=i.revision))
    c.record("Corrected extraction", i.id)
    c.db.commit()
    return {"id": iid, "status": i.status}


@router.post("/invoices/{iid}/baseline")
def baseline(iid: UUID, c=Depends(owner)):
    i = c.obj(Invoice, iid, True)
    if i.status != "analyzed" or not i.vendor_id:
        raise HTTPException(422, "Review invoice fields first.")
    f = fields_for(c, i)
    b = Baseline(
        workspace_id=c.wid,
        actor=c.uid,
        vendor_id=i.vendor_id,
        details={
            k: f[k]
            for k in (
                "account_match",
                "account_suffix",
                "vendor_id",
                "email",
                "unusual",
            )
            if k in f
        }
        | {"invoice": str(iid), "revision": i.revision},
    )
    c.db.add(b)
    i.accepted = True
    c.record("Confirmed vendor reference", iid)
    c.db.commit()
    return {"ok": True}


@router.get("/vendors")
def vendors(
    q: str = Query("", max_length=100),
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
    c=Depends(current),
):
    stmt = (
        select(
            Vendor.id,
            Vendor.name,
            func.count(Invoice.id).label("count"),
            func.count(Invoice.id).filter(Analysis.score >= 25).label("flagged"),
            func.max(Invoice.created_at).label("last_seen"),
        )
        .join(Invoice, Invoice.vendor_id == Vendor.id)
        .outerjoin(
            Analysis,
            (Analysis.invoice_id == Invoice.id)
            & (Analysis.version == Invoice.revision),
        )
        .where(
            Vendor.workspace_id == c.wid,
            Vendor.normalized.contains(norm(q), autoescape=True),
        )
        .group_by(Vendor.id)
        .order_by(Vendor.name, Vendor.id)
    )
    return page(c.db, stmt, offset, limit)


@router.get("/vendors/{vid}")
def vendor(vid: UUID, c=Depends(current)):
    v = c.obj(Vendor, vid)
    b = c.db.scalar(
        c.query(Baseline)
        .where(Baseline.vendor_id == vid)
        .order_by(Baseline.created_at.desc())
    )
    return {
        "id": vid,
        "name": v.name,
        "reference": (
            {
                "date": b.created_at,
                "invoice": b.details["invoice"],
                "account_suffix": b.details.get("account_suffix"),
            }
            if b
            else None
        ),
    }
