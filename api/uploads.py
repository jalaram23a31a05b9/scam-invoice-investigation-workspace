from uuid import UUID, uuid4
import hashlib
from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    Header,
    HTTPException,
    Response,
    Query,
)
from sqlalchemy.exc import IntegrityError
from .auth import current, writer, throttle
from .models import Invoice, File, Job
from .extraction import validate, parse
from .storage import store, fetch, remove

router = APIRouter(prefix="/api/v1")


@router.post("/invoices", status_code=202)
def upload(
    file: UploadFile,
    c=Depends(writer),
    key: str | None = Header(None, alias="Idempotency-Key", max_length=90),
):
    throttle("upload", c.uid, 10, 3600)
    data, media = validate(file)
    key = key or str(uuid4())

    def existing():
        i = c.db.scalar(
            c.query(Invoice).where(Invoice.actor == c.uid, Invoice.request_key == key)
        )
        if i:
            if c.obj(File, i.file_id).digest != hashlib.sha256(data).hexdigest():
                raise HTTPException(
                    409, "Upload key already used for another document."
                )
            return {"id": i.id, "status": i.status}

    prior = existing()
    if prior:
        return prior
    f = store(c, data, media)
    object_key = f.key
    try:
        i = Invoice(workspace_id=c.wid, actor=c.uid, file_id=f.id, request_key=key)
        c.db.add(i)
        c.db.flush()
        c.db.add(Job(workspace_id=c.wid, invoice_id=i.id, version=1))
        c.record("Invoice uploaded", i.id)
        c.db.commit()
    except IntegrityError:
        from .db import scope

        c.db.rollback()
        remove(object_key)
        scope(c.db, c.wid)
        result = existing()
        if result:
            return result
        raise
    return {"id": i.id, "status": i.status}


@router.get("/invoices/{iid}/preview")
def preview(iid: UUID, page: int = Query(1, ge=1, le=10), c=Depends(writer)):
    throttle("preview", c.uid, 60, 60)
    f = c.obj(File, c.obj(Invoice, iid).file_id)
    c.record("Viewed original page", iid)
    data = parse(fetch(f), f.media, "preview", page)
    c.db.commit()
    return Response(data, media_type="image/png")


@router.get("/files/{fid}/download")
def download(fid: UUID, c=Depends(writer)):
    f = c.obj(File, fid)
    c.record("File downloaded", fid)
    data = fetch(f)
    c.db.commit()
    ext = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}[f.media]
    return Response(
        data,
        media_type=f.media,
        headers={"Content-Disposition": f'attachment; filename="review-{fid}.{ext}"'},
    )


@router.post("/invoices/{iid}/retry", status_code=202)
def retry(iid: UUID, c=Depends(writer)):
    i = c.obj(Invoice, iid, True)
    if i.status != "failed":
        raise HTTPException(409, "Only failed uploads may be retried.")
    i.status = "queued"
    i.error = None
    c.db.add(Job(workspace_id=c.wid, invoice_id=iid, version=i.revision))
    c.record("Retried processing", iid)
    c.db.commit()
    return {"id": i.id, "status": i.status}
