"""Encrypted private local storage or private S3-compatible bucket."""

import hashlib
import os
import uuid
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet

from .models import File

cipher = Fernet(os.environ["DATA_KEY"].encode())
bucket = os.getenv("S3_BUCKET")
root = Path(os.getenv("STORAGE_DIR", "./storage")).resolve()


@lru_cache
def client():
    import boto3

    return boto3.client("s3", endpoint_url=os.getenv("S3_ENDPOINT") or None)


def store(c, data, media):
    key = uuid.uuid4().hex
    blob = cipher.encrypt(data)
    if bucket:
        client().put_object(
            Bucket=bucket, Key=key, Body=blob, ContentType="application/octet-stream"
        )
    else:
        root.mkdir(exist_ok=True, parents=True, mode=0o700)
        with (root / key).open("xb") as f:
            f.write(blob)
    item = File(
        workspace_id=c.wid,
        actor=c.uid,
        media=media,
        size=len(data),
        key=key,
        digest=hashlib.sha256(data).hexdigest(),
    )
    c.db.add(item)
    c.db.flush()
    return item


def fetch(item):
    data = (
        client().get_object(Bucket=bucket, Key=item.key)["Body"].read()
        if bucket
        else (root / item.key).read_bytes()
    )
    return cipher.decrypt(data)


def remove(key):
    if bucket:
        client().delete_object(Bucket=bucket, Key=key)
    else:
        (root / key).unlink(missing_ok=True)
