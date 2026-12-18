import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import REVOKED, current_user, get_db
from app.utils.security import create_token, decode_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
_attempts: dict[str, list[float]] = defaultdict(list)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=128)


def _limited(key: str) -> None:
    now = time.time()
    _attempts[key] = [stamp for stamp in _attempts[key] if now - stamp < 60]
    if len(_attempts[key]) >= 8:
        raise HTTPException(status_code=429, detail="Too many login attempts. Wait a minute and try again.")
    _attempts[key].append(now)


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    _limited(request.client.host if request.client else "unknown")
    from app.models.users import User
    user = db.query(User).filter(User.username == body.username).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_token(user.username, user.role)
    return {"access_token": token, "token_type": "bearer", "username": user.username, "role": user.role}


@router.post("/logout")
def logout(request: Request, user=Depends(current_user)):
    header = request.headers.get("authorization", "")
    token = header.removeprefix("Bearer ").strip()
    payload = decode_token(token) if token else None
    if payload and payload.get("jti"):
        REVOKED.add(payload["jti"])
    return {"ok": True, "username": user.username}


@router.get("/me")
def me(user=Depends(current_user)):
    return {"username": user.username, "role": user.role}


@router.post("/change-password")
def change_password(body: PasswordIn, user=Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"ok": True}
