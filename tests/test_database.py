from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
import pytest
from api.db import Session, scope
from api.models import Workspace, Vendor, Baseline, Member, User
from api.main import ready


def test_foundation():
    assert ready() == {"status": "ready"}
    with Session() as db:
        a, b = Workspace(name="first"), Workspace(name="second")
        db.add_all([a, b])
        db.flush()
        scope(db, a.id)
        vendor = Vendor(workspace_id=a.id, name="Example", normalized="example")
        db.add(vendor)
        db.flush()
        vid = vendor.id
        scope(db, b.id)
        assert db.scalar(select(Vendor).where(Vendor.id == vid)) is None
        u = User(
            name="Example", email=f"{uuid4()}@example.invalid", password_hash="unusable"
        )
        db.add(u)
        db.flush()
        with pytest.raises(IntegrityError), db.begin_nested():
            db.add(Baseline(workspace_id=b.id, vendor_id=vid, details={}, actor=u.id))
            db.flush()
        with pytest.raises(IntegrityError), db.begin_nested():
            db.add_all(
                [
                    Member(workspace_id=a.id, user_id=u.id, role="owner")
                    for _ in range(2)
                ]
            )
            db.flush()
