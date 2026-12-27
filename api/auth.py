from uuid import UUID
from datetime import timedelta
from dataclasses import dataclass
import os, hashlib, hmac
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy import select, case, delete
from sqlalchemy.orm import Session as DB
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
import jwt
from .db import Session, database, scope
from .models import Login, Member, User, Workspace, now, Limit, Audit

router = APIRouter(prefix="/api/v1")
secret = os.environ["SECRET_KEY"]
if len(secret) < 40:
    raise RuntimeError("Generate a random SECRET_KEY of at least 40 characters.")
hasher = PasswordHasher(memory_cost=32768, parallelism=1, time_cost=3)
dummy = hasher.hash(os.urandom(32))
bearer = HTTPBearer(auto_error=False)
denied = "Sign in again to continue."


class Credentials(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=12, max_length=128)


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")


class Invite(BaseModel):
    email: EmailStr
    role: Literal["investigator", "viewer"]


@dataclass
class Context:
    db: DB
    user: User
    membership: Member
    session: Login

    @property
    def wid(self):
        return self.membership.workspace_id

    @property
    def uid(self):
        return self.user.id

    @property
    def role(self):
        return self.membership.role

    def record(self, action, target=None):
        self.db.add(
            Audit(workspace_id=self.wid, actor=self.uid, action=action, target=target)
        )

    def obj(self, model, key, lock=False):
        stmt = select(model).where(model.id == key, model.workspace_id == self.wid)
        obj = self.db.scalar(stmt.with_for_update() if lock else stmt)
        if obj is None:
            raise HTTPException(404, "Record unavailable.")
        return obj

    def query(self, model):
        return select(model).where(model.workspace_id == self.wid)


def throttle(bucket, key, maximum, seconds):
    start = now()
    until = start + timedelta(seconds=seconds)
    keyed = hmac.new(
        secret.encode(), f"{bucket}:{key}".encode(), hashlib.sha256
    ).hexdigest()
    with Session.begin() as db:
        expired = Limit.until <= start
        query = (
            insert(Limit)
            .values(key=keyed, hits=1, until=until)
            .on_conflict_do_update(
                index_elements=["key"],
                set_={
                    "hits": case((expired, 1), else_=Limit.hits + 1),
                    "until": case((expired, until), else_=Limit.until),
                },
            )
            .returning(Limit.hits, Limit.until)
        )
        hits, end = db.execute(query).one()
        if hits == 1:
            db.execute(delete(Limit).where(Limit.until < start))
    if hits > maximum:
        raise HTTPException(
            429,
            "Too many requests. Please wait and retry.",
            headers={"Retry-After": str(max(1, int((end - start).total_seconds())))},
        )


def profile(ctx):
    workspaces = (
        ctx.db.execute(
            select(Workspace.id, Workspace.name, Member.role)
            .join(Member)
            .where(Member.user_id == ctx.uid)
            .order_by(Member.created_at)
        )
        .mappings()
        .all()
    )
    return dict(
        id=ctx.uid,
        name=ctx.user.name,
        email=ctx.user.email,
        role=ctx.role,
        workspace_id=ctx.wid,
        workspaces=workspaces,
    )


def issue(db, user, member):
    t = now()
    exp = t + timedelta(minutes=15)
    s = Login(user_id=user.id, expires=exp)
    db.add(s)
    db.flush()
    scope(db, member.workspace_id)
    ctx = Context(db, user, member, s)
    ctx.record("Signed in", user.id)
    token = jwt.encode(
        dict(iss="review", aud="web", sub=str(user.id), jti=str(s.id), iat=t, exp=exp),
        secret,
        algorithm="HS256",
    )
    data = profile(ctx)
    db.commit()
    return {"token": token, "user": data, "expires_at": exp}


@router.post("/auth/register", status_code=201)
def register(body: Registration, request: Request, db=Depends(database)):
    throttle("register", request.client.host, 12, 3600)
    u = User(
        email=str(body.email).lower(),
        name=body.name.strip(),
        password_hash=hasher.hash(body.password),
    )
    space = Workspace(name=u.name + "'s workspace")
    db.add_all([u, space])
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Registration unavailable. Try signing in.")
    member = Member(user_id=u.id, workspace_id=space.id, role="owner")
    db.add(member)
    return issue(db, u, member)


@router.post("/auth/login")
def login(body: Credentials, request: Request, db=Depends(database)):
    email = str(body.email).lower()
    throttle("source", request.client.host, 50, 900)
    throttle("account", email, 5, 900)
    u = db.scalar(select(User).where(User.email == email))
    try:
        hasher.verify(u.password_hash if u else dummy, body.password)
    except VerificationError:
        raise HTTPException(401, "Incorrect email or password.")
    if not u:
        raise HTTPException(401, "Incorrect email or password.")
    db.execute(
        delete(Limit).where(
            Limit.key
            == hmac.new(
                secret.encode(), f"account:{email}".encode(), hashlib.sha256
            ).hexdigest()
        )
    )
    member = db.scalar(
        select(Member).where(Member.user_id == u.id).order_by(Member.created_at)
    )
    return issue(db, u, member)


def current(
    token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db=Depends(database),
    wid: UUID | None = Header(None, alias="X-Workspace"),
):
    if not token:
        raise HTTPException(401, denied)
    try:
        p = jwt.decode(
            token.credentials,
            secret,
            algorithms=["HS256"],
            issuer="review",
            audience="web",
            options={"require": ["sub", "exp", "iat", "jti"]},
        )
        uid, sid = UUID(p["sub"]), UUID(p["jti"])
    except (ValueError, TypeError, jwt.InvalidTokenError):
        raise HTTPException(401, denied)
    session = db.get(Login, sid)
    if (
        not session
        or session.user_id != uid
        or session.revoked
        or session.expires <= now()
    ):
        raise HTTPException(401, denied)
    stmt = select(Member).where(Member.user_id == uid).order_by(Member.created_at)
    if wid:
        stmt = stmt.where(Member.workspace_id == wid)
    member = db.scalar(stmt)
    if not member:
        raise HTTPException(404, "Workspace unavailable.")
    scope(db, member.workspace_id)
    return Context(db, db.get(User, uid), member, session)


def writer(c=Depends(current)):
    if c.role == "viewer":
        raise HTTPException(403, "Investigator access required.")
    return c


def owner(c=Depends(current)):
    if c.role != "owner":
        raise HTTPException(403, "Owner access required.")
    return c


@router.get("/me")
def me(c=Depends(current)):
    return profile(c)


@router.post("/auth/logout")
def logout(c=Depends(current)):
    c.session.revoked = True
    c.record("Signed out", c.uid)
    c.db.commit()
    return {"ok": True}


@router.get("/members")
def members(c=Depends(owner)):
    return (
        c.db.execute(
            select(Member.id, Member.role, User.email, User.name)
            .join(User)
            .where(Member.workspace_id == c.wid)
        )
        .mappings()
        .all()
    )


@router.post("/members")
def add_member(body: Invite, c=Depends(owner)):
    throttle("team", c.uid, 20, 3600)
    u = c.db.scalar(select(User).where(User.email == str(body.email).lower()))
    if not u or u.id == c.uid:
        raise HTTPException(422, "Choose another registered account.")
    m = c.db.scalar(
        select(Member).where(Member.workspace_id == c.wid, Member.user_id == u.id)
    )
    if m and m.role == "owner":
        raise HTTPException(403, "Owner cannot be changed.")
    if not m:
        m = Member(user_id=u.id, workspace_id=c.wid)
        c.db.add(m)
    m.role = body.role
    c.record("Assigned " + m.role, u.id)
    c.db.commit()
    return {"ok": True}


@router.delete("/members/{mid}")
def remove(mid: UUID, c=Depends(owner)):
    m = c.obj(Member, mid)
    if m.role == "owner":
        raise HTTPException(403, "Cannot remove owner.")
    c.db.delete(m)
    c.record("Revoked access", m.user_id)
    c.db.commit()
    return {"ok": True}
