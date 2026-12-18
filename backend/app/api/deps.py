from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.users import User

REVOKED: set[str] = set()


def get_db():
    from app import database
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()


def current_user(db: Session = Depends(get_db)) -> User:
    user = db.query(User).filter(User.role == "admin").first() or db.query(User).first()
    if user is None:
        raise HTTPException(status_code=503, detail="No operator account is configured")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator role required")
    return user
