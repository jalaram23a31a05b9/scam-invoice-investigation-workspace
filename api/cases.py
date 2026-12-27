from uuid import UUID
from typing import Literal
from io import BytesIO
from xml.sax.saxutils import escape
from fastapi import APIRouter, Depends, HTTPException, UploadFile, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, distinct
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.pagesizes import A4
from . import ai
from .auth import current, writer, owner, throttle
from .models import (
    Invoice,
    Analysis,
    Link,
    Case,
    Note,
    Evidence,
    Report,
    Notification,
    Audit,
    User,
    now,
)
from .review import compact, page, detail
from .storage import store
from .extraction import validate, redact

router = APIRouter(prefix="/api/v1")


class NewCase(BaseModel):
    title: str = Field(min_length=3, max_length=150, pattern=r"\S")
    invoices: list[UUID] = Field(min_length=1, max_length=12)


class CaseNote(BaseModel):
    body: str = Field(min_length=1, max_length=3000, pattern=r"\S")


class Transition(BaseModel):
    status: Literal["investigating", "waiting", "closed"]
    reason: str = Field(min_length=1, max_length=500, pattern=r"\S")
    version: int


def append(c, case, text, kind):
    case.updated = now()
    case.version += 1
    n = Note(workspace_id=c.wid, case_id=case.id, actor=c.uid, kind=kind, body=text)
    c.db.add(n)
    c.db.flush()
    ai.chunk(c, "Case note " + str(n.id)[:8], text, case.version, cid=case.id)
    c.record(kind, case.id)


@router.post("/investigations", status_code=201)
def create_case(body: NewCase, c=Depends(writer)):
    case = Case(workspace_id=c.wid, actor=c.uid, title=body.title.strip(), version=0)
    c.db.add(case)
    c.db.flush()
    for iid in set(body.invoices):
        c.obj(Invoice, iid)
        c.db.add(Link(case_id=case.id, invoice_id=iid, workspace_id=c.wid))
    append(c, case, "Investigation opened.", "Case opened")
    c.db.commit()
    return {"id": case.id}


@router.get("/investigations")
def cases(
    high: bool = False,
    pending: bool = False,
    q: str = Query("", max_length=100),
    status: str = "",
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    c=Depends(current),
):
    stmt = (
        select(
            Case.id,
            Case.title,
            Case.created_at,
            Case.status,
            Case.updated,
            func.count(Link.id).label("count"),
            func.max(Analysis.score).label("highest"),
        )
        .select_from(Case)
        .join(Link, Link.case_id == Case.id)
        .join(Invoice, Invoice.id == Link.invoice_id)
        .outerjoin(
            Analysis,
            (Analysis.invoice_id == Invoice.id)
            & (Analysis.version == Invoice.revision),
        )
        .where(Case.workspace_id == c.wid, Case.title.icontains(q, autoescape=True))
        .group_by(Case.id)
        .order_by(Case.updated.desc(), Case.id)
    )
    if high or pending:
        stmt = stmt.where(Case.status != "closed")
    if high:
        stmt = stmt.having(func.max(Analysis.score) >= 50)
    if status:
        stmt = stmt.where(Case.status == status)
    return page(c.db, stmt, offset, limit)


@router.get("/investigations/{cid}")
def case_detail(cid: UUID, c=Depends(current)):
    k = c.obj(Case, cid)
    invoices = (
        c.db.execute(
            compact()
            .join(Link, Link.invoice_id == Invoice.id)
            .where(Link.case_id == cid)
            .order_by(Invoice.created_at)
        )
        .mappings()
        .all()
    )
    notes = (
        c.db.execute(
            select(Note.id, Note.body, Note.created_at, Note.kind, User.name)
            .join(User, User.id == Note.actor)
            .where(Note.case_id == cid)
            .order_by(Note.created_at.desc())
        )
        .mappings()
        .all()
    )
    evidence = (
        c.db.execute(
            select(Evidence.file_id, Evidence.label, Evidence.created_at).where(
                Evidence.case_id == cid
            )
        )
        .mappings()
        .all()
    )
    reports = (
        c.db.execute(
            select(Report.file_id, Report.version, Report.created_at)
            .where(Report.case_id == cid)
            .order_by(Report.created_at.desc())
        )
        .mappings()
        .all()
    )
    return dict(
        id=cid,
        title=k.title,
        status=k.status,
        version=k.version,
        notes=notes,
        invoices=invoices,
        evidence=evidence,
        reports=reports,
        created_at=k.created_at,
    )


@router.patch("/investigations/{cid}")
def transition(cid: UUID, body: Transition, c=Depends(writer)):
    k = c.obj(Case, cid, True)
    if k.version != body.version:
        raise HTTPException(
            412, "Another reviewer changed this case. Refresh before updating."
        )
    if (
        body.status
        not in {
            "open": ["investigating"],
            "investigating": ["waiting", "closed"],
            "waiting": ["investigating"],
            "closed": ["investigating"],
        }[k.status]
    ):
        raise HTTPException(409, "Invalid case transition.")
    if k.status == "closed" and c.role != "owner":
        raise HTTPException(403, "Only owners can reopen a case.")
    k.status = body.status
    append(c, k, body.reason, "Status · " + k.status)
    c.db.commit()
    return {"ok": True}


@router.post("/investigations/{cid}/notes")
def add_note(cid: UUID, body: CaseNote, c=Depends(writer)):
    k = c.obj(Case, cid, True)
    append(c, k, body.body, "Note added")
    c.db.commit()
    return {"ok": True}


@router.post("/investigations/{cid}/evidence")
def add_file(cid: UUID, file: UploadFile, c=Depends(writer)):
    throttle("evidence", c.uid, 10, 3600)
    c.obj(Case, cid)
    data, media = validate(file)
    k = c.obj(Case, cid, True)
    f = store(c, data, media)
    label = "Supporting " + media.split("/")[-1].upper() + " · " + str(f.id)[:8]
    c.db.add(Evidence(workspace_id=c.wid, case_id=cid, file_id=f.id, label=label))
    append(c, k, label, "Evidence attached")
    c.db.commit()
    return {"ok": True}


def make_report(k, details):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, topMargin=44, bottomMargin=50, title="Investigation report"
    )
    styles = getSampleStyleSheet()
    styles["Heading2"].textColor = colors.HexColor("#006D64")
    story = []

    def add(text, style="BodyText"):
        story.append(Paragraph(escape(str(text)), styles[style]))

    add("INVOICE REVIEW   /   " + str(k["id"])[:8], "Heading2")
    add(redact(k["title"]), "Title")
    add(
        f"Case revision {k['version']} | {k['status'].upper()} | {now():%Y-%m-%d %H:%M} UTC"
    )
    add(
        "Review priorities reflect evidence and rules. No external identity or bank verification was performed. This report cannot authorize payment."
    )
    for i in details:
        f = i["fields"]
        add(
            "Invoice " + str(i["id"])[:8] + " / revision " + str(i["revision"]),
            "Heading2",
        )
        add("Source fields", "Heading3")
        for key in [
            "vendor",
            "number",
            "date",
            "due",
            "currency",
            "subtotal",
            "tax",
            "total",
            "account_suffix",
        ]:
            if key in f:
                add(
                    f"{key.replace('_', ' ').title()} · {redact(str(f[key]))} (source {f.get('sources', {}).get(key, 'unknown')})"
                )
        add("Rule assessment", "Heading3")
        add(
            f"{i['band']} | {i['score']} / 100"
            if i["band"]
            else "Unscored · " + i["status"]
        )
        for h in i["indicators"]:
            add(f"+{h['points']} · {h['explanation']} ({', '.join(h['sources'])})")
            add("Follow-up · " + h["action"])
        assessment = i["assessment"]
        add(
            "AI assessment · " + assessment.get("status", "pending").replace("_", " "),
            "Heading3",
        )
        for fact in assessment.get("claims", []):
            add(fact["text"] + " [" + fact["source"] + "]")
    add("Case timeline", "Heading2")
    for n in reversed(k["notes"]):
        add(f"{n['created_at']:%Y-%m-%d %H:%M} | {n['kind']} | {redact(n['body'])}")
    add("Supporting evidence", "Heading2")
    for e in k["evidence"]:
        add(e["label"])
    if not k["evidence"]:
        add("No supporting files were attached.")

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 9)
        canvas.drawString(
            70, 26, f"Private  /  Investigation report     •     {doc.page}"
        )

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


@router.post("/investigations/{cid}/reports")
def export(cid: UUID, c=Depends(writer)):
    throttle("reports", c.uid, 30, 3600)
    c.obj(Case, cid, True)
    k = case_detail(cid, c)
    pdf = make_report(k, [detail(row.id, c) for row in k["invoices"]])
    f = store(c, pdf, "application/pdf")
    c.db.add(
        Report(workspace_id=c.wid, case_id=cid, file_id=f.id, version=k["version"])
    )
    c.record("PDF report created", cid)
    c.db.commit()
    return {"file_id": f.id}


@router.get("/dashboard")
def dashboard(c=Depends(current)):
    bands = {key: 0 for key in ("Low", "Medium", "High", "Critical")}
    current_result = (Invoice.id == Analysis.invoice_id) & (
        Invoice.revision == Analysis.version
    )
    counts = c.db.execute(
        select(Analysis.band, func.count())
        .join(Invoice, current_result)
        .where(Invoice.workspace_id == c.wid)
        .group_by(Analysis.band)
    )
    bands.update({band: n for band, n in counts if band})
    pending = c.db.scalar(
        select(func.count(Case.id)).where(
            Case.status != "closed", Case.workspace_id == c.wid
        )
    )
    high = c.db.scalar(
        select(func.count(distinct(Case.id)))
        .select_from(Case)
        .join(Link, Link.case_id == Case.id)
        .join(Invoice, Invoice.id == Link.invoice_id)
        .join(Analysis, current_result)
        .where(
            Case.status != "closed", Case.workspace_id == c.wid, Analysis.score >= 50
        )
    )
    today = now()
    labels = [
        f"{x // 12:04}-{x % 12 + 1:02}"
        for x in range(today.year * 12 + today.month - 6, today.year * 12 + today.month)
    ]
    months = {x: {"month": x, "opened": 0, "closed": 0} for x in labels}
    month = func.to_char(func.timezone("UTC", Audit.created_at), "YYYY-MM")
    for m, event, n in c.db.execute(
        select(month, Audit.action, func.count())
        .where(
            Audit.workspace_id == c.wid,
            Audit.action.in_(["Case opened", "Status · closed"]),
            month.in_(labels),
        )
        .group_by(month, Audit.action)
    ):
        months[m]["opened" if event == "Case opened" else "closed"] = n
    total = sum(bands.values())
    return dict(
        analyzed=total,
        suspicious=total - bands["Low"],
        high=high,
        pending=pending,
        bands=bands,
        months=list(months.values()),
        recent=activity(0, 6, c),
        unread=c.db.scalar(
            select(func.count(Notification.id)).where(
                Notification.actor == c.uid, Notification.seen.is_(False)
            )
        ),
    )


@router.get("/audit")
def activity(
    offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100), c=Depends(owner)
):
    return page(
        c.db,
        select(Audit.id, Audit.created_at, Audit.action, Audit.target, User.name)
        .join(User, User.id == Audit.actor)
        .where(Audit.workspace_id == c.wid)
        .order_by(Audit.created_at.desc()),
        offset,
        limit,
    )


@router.get("/notifications")
def alerts(c=Depends(current)):
    return (
        c.db.execute(
            select(
                Notification.id,
                Notification.created_at,
                Notification.invoice_id,
                Notification.body,
                Notification.seen,
            )
            .where(Notification.actor == c.uid, Notification.workspace_id == c.wid)
            .order_by(Notification.seen, Notification.created_at.desc())
            .limit(30)
        )
        .mappings()
        .all()
    )


@router.patch("/notifications/{nid}")
def seen(nid: UUID, c=Depends(current)):
    n = c.obj(Notification, nid)
    if n.actor != c.uid:
        raise HTTPException(404, "Notification unavailable.")
    n.seen = True
    c.db.commit()
    return {"ok": True}
