import json, logging, os, time, uuid
from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from .db import Session

app = FastAPI(title="Scam & Invoice Investigation Workspace", version="1.0.0")
origins = os.getenv("ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Idempotency-Key",
        "If-Match",
        "X-Workspace",
    ],
)
log = logging.getLogger("uvicorn.error")


def failure(request, status, detail, headers=None):
    return JSONResponse(
        {"detail": detail, "request_id": request.state.trace},
        status_code=status,
        headers=headers,
    )


@app.exception_handler(HTTPException)
async def invalid(req, exc):
    return failure(req, exc.status_code, exc.detail, exc.headers)


@app.exception_handler(RequestValidationError)
async def bad_model(req, exc):
    err = exc.errors()[0]
    return failure(req, 422, f"Check {err['loc'][-1]}: {err['msg'][:120]}")


@app.middleware("http")
async def access(req: Request, call_next):
    req.state.trace = uuid.uuid4().hex
    start = time.monotonic()
    try:
        res = await call_next(req)
    except Exception as exc:
        log.error(json.dumps(dict(trace=req.state.trace, error=type(exc).__name__)))
        res = failure(req, 500, "Unable to complete this request.")
    res.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
            "X-Request-ID": req.state.trace,
        }
    )
    log.info(
        json.dumps(
            dict(
                trace=req.state.trace,
                method=req.method,
                route=getattr(req.scope.get("route"), "path", "unknown"),
                status=res.status_code,
                ms=round((time.monotonic() - start) * 1000),
            )
        )
    )
    return res


@app.get("/health/live")
def live():
    return {"status": "ok"}


@app.get("/health/ready")
def ready():
    try:
        with Session() as db:
            version, restricted = db.execute(
                text(
                    "SELECT version_num, (SELECT NOT (rolsuper OR rolbypassrls) FROM pg_roles WHERE rolname=current_user) FROM alembic_version"
                )
            ).one()
            if version == "0001" and restricted:
                return {"status": "ready"}
    except Exception:
        pass
    raise HTTPException(503, "Database or migration unavailable")


from . import auth

app.include_router(auth.router)

from . import uploads

app.include_router(uploads.router)


class RequestLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] in ("POST", "PUT", "PATCH"):
            headers = dict(scope["headers"])
            maximum = (
                11 * 1024**2
                if headers.get(b"content-type", b"").startswith(b"multipart/form-data")
                else 65536
            )
            size = headers.get(b"content-length", b"")
            if not size.isdigit() or len(size) > 12 or int(size) > maximum:
                return await JSONResponse(
                    {
                        "detail": "Content length required and must fit the request limit."
                    },
                    status_code=413 if size else 411,
                )(scope, receive, send)
        return await self.app(scope, receive, send)


app.add_middleware(RequestLimit)
from . import review

app.include_router(review.router)
from . import cases

app.include_router(cases.router)
from . import chat

app.include_router(chat.router)
