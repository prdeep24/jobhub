# Copyright (c) 2026 Pardeep. All rights reserved.
import logging, os, smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import ForeignKey, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column
from . import auth, models as m, schemas as s
from .db import Base, engine, get_db

class Link(Base):
    __tablename__ = "seeker_applications"
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

Link.__table__.create(engine, checkfirst=True)
router = APIRouter()

class Forgot(BaseModel):
    email: EmailStr

class Reset(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=72)

class Code(BaseModel):
    code: str

@router.get("/job-seeker")
@router.get("/employer")
def page():
    return FileResponse("static/portal.html")

@router.post("/api/seeker/register", status_code=201)
def register(d: s.Register, db=Depends(get_db)):
    db.add(m.User(email=d.email.lower(), company=d.company, role="seeker",
                  approved=True, password_hash=auth.hash_password(d.password)))
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return {"message": "Account created. Please login."}

def send_mail(to, link):
    if not os.getenv("SMTP_HOST"):
        logging.getLogger("uvicorn.error").warning("Reset link for %s: %s", to, link)
        return
    msg = EmailMessage()
    msg["Subject"], msg["To"] = "JobHub password reset", to
    msg["From"] = os.getenv("SMTP_FROM") or os.environ["SMTP_USER"]
    msg.set_content(f"Reset your password (valid for 30 minutes):\n{link}")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587"))) as smtp:
        smtp.starttls()
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
        smtp.send_message(msg)

@router.post("/api/forgot")
def forgot(d: Forgot, tasks: BackgroundTasks, db=Depends(get_db)):
    u = db.scalar(select(m.User).where(m.User.email == d.email.lower()))
    if u:
        exp = datetime.now(timezone.utc) + timedelta(minutes=30)
        token = jwt.encode({"sub": str(u.id), "exp": exp},
                           auth.SECRET + u.password_hash, algorithm="HS256")
        base = os.getenv("BASE_URL", "https://jobs-project.pardeeplabs.com")
        tasks.add_task(send_mail, u.email, f"{base}/job-seeker#reset={token}")
    return {"message": "If this email is registered, a reset link has been sent."}

@router.post("/api/reset")
def reset(d: Reset, db=Depends(get_db)):
    try:
        uid = jwt.decode(d.token, options={"verify_signature": False})["sub"]
        u = db.get(m.User, int(uid))
        jwt.decode(d.token, auth.SECRET + u.password_hash, algorithms=["HS256"])
    except Exception:
        raise HTTPException(400, "Reset link is invalid or expired")
    u.password_hash = auth.hash_password(d.password)
    db.commit()
    return {"message": "Password changed. Please login."}

@router.post("/api/me/applications")
def add_mine(d: Code, u=Depends(auth.current_user), db=Depends(get_db)):
    a = db.scalar(select(m.Application).where(m.Application.code == d.code.strip()))
    if u.role != "seeker" or not a:
        raise HTTPException(404, "No application with this code")
    link = db.get(Link, a.id)
    if link and link.user_id != u.id:
        raise HTTPException(409, "This application belongs to another account")
    if not link:
        db.add(Link(application_id=a.id, user_id=u.id))
        db.commit()
    return {"ok": True}

@router.get("/api/me/applications")
def mine(u=Depends(auth.current_user), db=Depends(get_db)):
    q = (select(m.Application, m.Job).join(Link, Link.application_id == m.Application.id)
         .join(m.Job, m.Job.id == m.Application.job_id).where(Link.user_id == u.id))
    return [{"job": j.title, "company": j.owner.company, "status": a.status}
            for a, j in db.execute(q)]
