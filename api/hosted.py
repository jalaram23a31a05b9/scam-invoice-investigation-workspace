"""Small, single-instance deployment profile with a bounded job consumer."""

import logging
import os
import threading

from fastapi.staticfiles import StaticFiles

from .main import app
from .worker import once

if not os.environ.get("S3_BUCKET") and os.getenv("LOCAL_TEST_MODE") != "1":
    raise RuntimeError("A private durable S3_BUCKET is required for the hosted profile")
wake = threading.Event()


def consume():
    while True:
        wake.wait()
        wake.clear()
        # Drain while active. Periodic short retries let failed jobs reach their next due time.
        for delay in (0, 3, 6):
            if delay:
                wake.wait(delay)
            try:
                while once():
                    pass
            except Exception as err:
                logging.error("worker_error=%s", type(err).__name__)


@app.middleware("http")
async def wake_consumer(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/") and (
        response.status_code == 202 or request.url.path.startswith("/api/v1/invoices/")
    ):
        wake.set()
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'"
        )
    return response


threading.Thread(target=consume, daemon=True, name="analysis").start()
wake.set()
app.mount("/", StaticFiles(directory=os.getenv("WEB_DIST", "web/dist"), html=True), name="react")
