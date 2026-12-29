import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .schemas import Credentials

SECRET = os.getenv("JWT_SECRET", "")
if len(SECRET) < 32:
    raise RuntimeError("Set JWT_SECRET (32+ characters) in the .env file")

router = APIRouter(prefix="/auth")
bearer = HTTPBearer()


def token_for(user: User) -> dict:
    expires = datetime.now(timezone.utc) + timedelta(days=1)
    return {"token": jwt.encode({"sub": str(user.id), "exp": expires}, SECRET, "HS256")}


@router.post("/register", status_code=201)
def register(data: Credentials, db: Session = Depends(get_db)):
    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    user = User(email=data.email.lower(), password_hash=hashed)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return token_for(user)


@router.post("/login")
def login(data: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not bcrypt.checkpw(data.password.encode(), user.password_hash.encode()):
        raise HTTPException(401, "Wrong email or password")
    return token_for(user)


def current_user(
    header: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    try:
        user_id = int(jwt.decode(header.credentials, SECRET, algorithms=["HS256"])["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(401, "Please log in")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(401, "Please log in")
    return user
