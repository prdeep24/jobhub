# Copyright (c) 2026 Pardeep. All rights reserved.
import os, secrets
from datetime import datetime, timedelta, timezone
import bcrypt, jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from .db import get_db
from .models import User

# set SECRET_KEY in production, otherwise logins reset on every restart
SECRET = os.getenv("SECRET_KEY") or secrets.token_hex(32)
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()

def check_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode()[:72], h.encode())

def make_token(user_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"sub": str(user_id), "exp": exp}, SECRET, algorithm="HS256")

def current_user(token: str = Depends(oauth2), db=Depends(get_db)) -> User:
    try:
        user = db.get(User, int(jwt.decode(token, SECRET, algorithms=["HS256"])["sub"]))
    except jwt.PyJWTError:
        user = None
    if not user:
        raise HTTPException(401, "Invalid token")
    return user
