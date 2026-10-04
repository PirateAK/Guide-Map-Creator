"""Dual auth: email/password (JWT cookies) + Emergent-managed Google sign-in (session tokens)."""
import os
import secrets
import uuid
from datetime import datetime, timezone, timedelta

import bcrypt
import jwt as pyjwt
import requests
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from pydantic import BaseModel

from db_conn import get_client_db

_, db = get_client_db()
auth_router = APIRouter(prefix="/api/auth")
JWT_ALG = "HS256"
EMERGENT_SESSION_URL = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"


def _secret():
    return os.environ["JWT_SECRET"]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def _now():
    return datetime.now(timezone.utc)


def create_access_token(user_id: str, email: str) -> str:
    return pyjwt.encode({"sub": user_id, "email": email, "exp": _now() + timedelta(minutes=60), "type": "access"},
                        _secret(), algorithm=JWT_ALG)


def create_refresh_token(user_id: str) -> str:
    return pyjwt.encode({"sub": user_id, "exp": _now() + timedelta(days=7), "type": "refresh"},
                        _secret(), algorithm=JWT_ALG)


def _set_cookie(response: Response, key: str, value: str, max_age: int):
    response.set_cookie(key=key, value=value, httponly=True, secure=True, samesite="none", max_age=max_age, path="/")


def _set_jwt_cookies(response: Response, uid: str, email: str):
    _set_cookie(response, "access_token", create_access_token(uid, email), 3600)
    _set_cookie(response, "refresh_token", create_refresh_token(uid), 604800)


def _public(user: dict) -> dict:
    return {"id": user["_id"], "email": user.get("email"), "name": user.get("name") or "",
            "picture": user.get("picture") or "", "auth": "google" if not user.get("password_hash") else "password"}


def _user_by_id(uid: str):
    return db.users.find_one({"_id": uid})


def get_current_user(request: Request) -> dict:
    candidates = []
    for c in (request.cookies.get("session_token"), request.cookies.get("access_token")):
        if c:
            candidates.append(c)
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        candidates.append(auth_header[7:])
    for token in candidates:
        if token.count(".") == 2:
            try:
                payload = pyjwt.decode(token, _secret(), algorithms=[JWT_ALG])
                if payload.get("type") != "access":
                    continue
                user = _user_by_id(payload["sub"])
                if user:
                    return _public(user)
            except pyjwt.PyJWTError:
                continue
        else:
            sess = db.user_sessions.find_one({"session_token": token})
            if not sess:
                continue
            expires = sess.get("expires_at")
            if isinstance(expires, str):
                expires = datetime.fromisoformat(expires)
            if expires and expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires and expires < _now():
                continue
            user = _user_by_id(sess["user_id"])
            if user:
                return _public(user)
    raise HTTPException(status_code=401, detail="Not authenticated")


# ---- brute force ----
LOCK_AFTER, LOCK_MINUTES = 5, 15


def _bf_key(request: Request, email: str) -> str:
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0].strip()
    return f"{ip}:{email}"


def _bf_check(key: str):
    doc = db.login_attempts.find_one({"_id": key})
    if not doc:
        return
    locked = doc.get("locked_until")
    if locked and datetime.fromisoformat(locked) > _now():
        raise HTTPException(status_code=429, detail="Too many failed attempts — try again in a few minutes")


def _bf_fail(key: str):
    doc = db.login_attempts.find_one({"_id": key}) or {"_id": key, "count": 0}
    count = doc.get("count", 0) + 1
    upd = {"count": count, "last": _now().isoformat()}
    if count >= LOCK_AFTER:
        upd["locked_until"] = (_now() + timedelta(minutes=LOCK_MINUTES)).isoformat()
        upd["count"] = 0
    db.login_attempts.replace_one({"_id": key}, {"_id": key, **upd}, upsert=True)


def _bf_clear(key: str):
    db.login_attempts.delete_one({"_id": key})


# ---- endpoints ----
class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


class SessionRequest(BaseModel):
    session_id: str


@auth_router.post("/register")
def register(req: RegisterRequest, response: Response):
    email = req.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Enter a valid email address")
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    if db.users.find_one({"email": email}):
        raise HTTPException(status_code=400, detail="An account with this email already exists — sign in instead")
    uid = f"user_{uuid.uuid4().hex[:12]}"
    user = {"_id": uid, "email": email, "name": req.name.strip() or email.split("@")[0],
            "password_hash": hash_password(req.password), "picture": "", "created_at": _now().isoformat()}
    db.users.insert_one(user)
    _set_jwt_cookies(response, uid, email)
    return _public(user)


@auth_router.post("/login")
def login(req: LoginRequest, request: Request, response: Response):
    email = req.email.strip().lower()
    key = _bf_key(request, email)
    _bf_check(key)
    user = db.users.find_one({"email": email})
    if not user or not user.get("password_hash") or not verify_password(req.password, user["password_hash"]):
        _bf_fail(key)
        if user and not user.get("password_hash"):
            raise HTTPException(status_code=401, detail="This account uses Google sign-in — use the Google button")
        raise HTTPException(status_code=401, detail="Invalid email or password")
    _bf_clear(key)
    _set_jwt_cookies(response, user["_id"], email)
    return _public(user)


@auth_router.post("/session")
def google_session(req: SessionRequest, response: Response):
    try:
        r = requests.get(EMERGENT_SESSION_URL, headers={"X-Session-ID": req.session_id}, timeout=20)
        r.raise_for_status()
        data = r.json()
    except Exception:
        raise HTTPException(status_code=401, detail="Google sign-in could not be verified — try again")
    email = (data.get("email") or "").strip().lower()
    if not email:
        raise HTTPException(status_code=401, detail="Google sign-in returned no email")
    user = db.users.find_one({"email": email})
    if not user:
        uid = f"user_{uuid.uuid4().hex[:12]}"
        user = {"_id": uid, "email": email, "name": data.get("name") or email.split("@")[0],
                "picture": data.get("picture") or "", "created_at": _now().isoformat()}
        db.users.insert_one(user)
    else:
        db.users.update_one({"_id": user["_id"]}, {"$set": {"name": data.get("name") or user.get("name"),
                                                            "picture": data.get("picture") or user.get("picture", "")}})
        user = db.users.find_one({"_id": user["_id"]})
    session_token = data.get("session_token") or secrets.token_urlsafe(32)
    db.user_sessions.insert_one({"_id": str(uuid.uuid4()), "user_id": user["_id"], "session_token": session_token,
                                 "expires_at": (_now() + timedelta(days=7)).isoformat(),
                                 "created_at": _now().isoformat()})
    _set_cookie(response, "session_token", session_token, 7 * 24 * 3600)
    return _public(user)


@auth_router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user


@auth_router.post("/refresh")
def refresh(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token")
    try:
        payload = pyjwt.decode(token, _secret(), algorithms=[JWT_ALG])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")
    except pyjwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user = _user_by_id(payload["sub"])
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    _set_cookie(response, "access_token", create_access_token(user["_id"], user["email"]), 3600)
    return _public(user)


@auth_router.post("/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get("session_token")
    if token:
        db.user_sessions.delete_one({"session_token": token})
    for k in ("access_token", "refresh_token", "session_token"):
        response.delete_cookie(k, path="/")
    return {"ok": True}


def seed_creator():
    email = "creator@guidemapcreator.com"
    password = "creator123"
    existing = db.users.find_one({"email": email})
    if existing is None:
        db.users.insert_one({"_id": f"user_{uuid.uuid4().hex[:12]}", "email": email, "name": "Demo Creator",
                             "password_hash": hash_password(password), "picture": "",
                             "created_at": _now().isoformat()})
    elif not existing.get("password_hash") or not verify_password(password, existing["password_hash"]):
        db.users.update_one({"email": email}, {"$set": {"password_hash": hash_password(password)}})
