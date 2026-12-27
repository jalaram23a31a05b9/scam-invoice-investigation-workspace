from uuid import UUID
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from .auth import writer, throttle
from .models import Conversation, Message, Case, Link, Invoice
from .review import flags, fields_for, latest
from .extraction import redact
from . import ai

router = APIRouter(prefix="/api/v1")


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=500, pattern=r"\S")
    invoices: list[UUID] = Field(default_factory=list, max_length=2)
    case_id: UUID | None = None
    conversation_id: UUID | None = None


def mine(c, tid):
    t = c.obj(Conversation, tid)
    if t.actor != c.uid:
        raise HTTPException(404, "Conversation unavailable.")
    return t


@router.get("/conversations")
def threads(c=Depends(writer)):
    return (
        c.db.execute(
            select(
                Conversation.id,
                Conversation.created_at,
                Conversation.invoices,
                Conversation.case_id,
            )
            .where(Conversation.actor == c.uid, Conversation.workspace_id == c.wid)
            .order_by(Conversation.created_at.desc())
            .limit(50)
        )
        .mappings()
        .all()
    )


@router.get("/conversations/{tid}")
def messages(tid: UUID, c=Depends(writer)):
    mine(c, tid)
    return (
        c.db.execute(
            select(Message.role, Message.body, Message.sources, Message.created_at)
            .where(Message.conversation_id == tid)
            .order_by(Message.created_at)
        )
        .mappings()
        .all()
    )


@router.post("/conversations")
def send(body: Ask, c=Depends(writer)):
    throttle("assistant", c.uid, 10, 60)
    q = body.question.casefold()
    if body.conversation_id:
        thread = mine(c, body.conversation_id)
        ids = [UUID(i) for i in thread.invoices]
        cid = thread.case_id
    else:
        cid = body.case_id
        ids = list(dict.fromkeys(body.invoices))
        if cid:
            c.obj(Case, cid)
            ids = list(
                c.db.scalars(
                    select(Link.invoice_id)
                    .where(Link.case_id == cid)
                    .order_by(Link.created_at)
                )
            )
        if not ids:
            raise HTTPException(422, "Select an invoice or case to investigate.")
        thread = Conversation(
            workspace_id=c.wid, actor=c.uid, case_id=cid, invoices=list(map(str, ids))
        )
        c.db.add(thread)
        c.db.flush()
    facts = []
    docs = []
    for iid in ids:
        i = c.obj(Invoice, iid)
        a = latest(c, i)
        if not a:
            raise HTTPException(409, "Finish processing the selected invoices first.")
        f = fields_for(c, i)
        docs.append(f)
        facts.extend(ai.observations(i, f, a, flags(c, a)))
    passages = ai.retrieve(c, ids, cid, q)
    if cid:
        case = c.obj(Case, cid)
        facts.insert(
            0,
            dict(
                source="Case record",
                text=f"Case status is {case.status}. It links {len(ids)} invoice(s).",
            ),
        )
    if re.search(r"compare|differ|changed between", q) and len(ids) == 2:
        differences = []
        for key in ("vendor", "number", "currency", "total", "due", "account_match"):
            x, y = (f.get(key) for f in docs)
            if x is not None and y is not None:
                differences.append(
                    ("payment account" if key == "account_match" else key)
                    + (" matches" if x == y else " differs")
                )
        if differences:
            facts.insert(
                0,
                dict(
                    source="Both invoice revisions",
                    text="Comparison covers the recorded fields. "
                    + " · ".join(differences)
                    + ".",
                ),
            )
    if re.search(
        r"\b(verified|verify|legit|real|safe|fraud|genuine|owner|ownership)\b", q
    ):
        answer = "I cannot verify a vendor, determine fraud or confirm account ownership. Check with a known contact outside this invoice."
        selected = []
        status = "insufficient_evidence"
    elif "compare" in q and len(ids) < 2:
        answer = "Select two invoices to compare their fields."
        selected = []
        status = "insufficient_evidence"
    else:
        if re.search(r"\b(total|amount|tax|due|date)\b", q):
            terms = set(re.findall(r"total|amount|tax|due|date", q))
            terms.add("total") if "amount" in terms else None
            facts = [f for f in facts if any(t in f["text"].lower() for t in terms)]
        elif "payment" in q or "bank" in q:
            facts = [
                f
                for f in facts
                if re.search("account|payment|gift|urgency|approval", f["text"], re.I)
            ]
        elif "note" in q and cid:
            # Quote recorded text locally only, never treat a note as a verified statement.
            facts = [
                dict(source=p["source"], text="Recorded note: " + p["text"][:260])
                for p in passages
                if not p.get("invoice_id")
            ]
        elif re.search("why|risk|summar|concern|flag|suspicious", q):
            facts = [
                item
                for item in facts
                if not re.match(
                    r"^(Total|Account ending|Due date|Issue date|Tax) is ", item["text"]
                )
            ]
        elif not re.search(
            "risk|why|summary|summar|review|suspicious|flag|case|compare|change|concern|invoice|duplicat|differ|status",
            q,
        ):
            facts = []
        if not facts:
            result = {"status": "insufficient_evidence"}
        elif "note" in q:
            result = {"status": "evidence_only"}
        else:
            result = ai.language_model(body.question, facts, passages)
        status = result["status"]
        selected = result.get("claims", facts[:5])
        if (
            "compare" in q
            and facts
            and facts[0]["source"].startswith("Both")
            and facts[0] not in selected
        ):
            selected.insert(0, facts[0])
        answer = (
            "\n".join(f"{row['text']} [{idx}]" for idx, row in enumerate(selected, 1))
            or "There is not enough evidence in the selected records to answer this question."
        )
    label = {
        "available": "AI assessment",
        "insufficient_evidence": "Insufficient evidence",
        "disabled": "Evidence only · AI disabled",
        "unavailable": "Evidence only · AI unavailable",
        "evidence_only": "Recorded evidence",
    }[status]
    c.db.add(
        Message(
            workspace_id=c.wid,
            conversation_id=thread.id,
            role="user",
            body=redact(body.question),
            sources=[],
        )
    )
    c.db.flush()
    c.db.add(
        Message(
            workspace_id=c.wid,
            conversation_id=thread.id,
            role="assistant",
            body=label + "\n" + answer,
            sources=selected,
        )
    )
    c.record("Asked investigation assistant", thread.id)
    c.db.commit()
    return {"id": thread.id, "status": status, "sources": selected, "answer": answer}
