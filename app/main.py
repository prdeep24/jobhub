# Copyright (c) 2026 Pardeep. All rights reserved.
import secrets
from pathlib import Path
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from pydantic import EmailStr
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from . import auth, models as m, schemas as s
from .db import Base, engine, get_db

Base.metadata.create_all(engine)
app = FastAPI(title="JobHub API")
UPLOADS = Path("uploads")
UPLOADS.mkdir(exist_ok=True)
NEXT = {"applied": ["shortlisted", "rejected"], "shortlisted": ["interview", "rejected"],
        "interview": ["offered", "rejected"], "offered": ["hired", "rejected"]}

def job_out(j):
    return dict(id=j.id, title=j.title, location=j.location, type=j.type, salary=j.salary,
                tags=j.tags, company=j.owner.company, created_at=j.created_at.isoformat() + "Z")

def own_job(job_id, user, db):
    job = db.get(m.Job, job_id)
    if not job or job.owner_id != user.id:
        raise HTTPException(404, "Job not found")
    return job

def admin(user=Depends(auth.current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Admin only")
    return user

def save(db, message):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, message)

@app.post("/api/auth/register", status_code=201)
def register(d: s.Register, db=Depends(get_db)):
    db.add(m.User(email=d.email.lower(), company=d.company, password_hash=auth.hash_password(d.password)))
    save(db, "Email already registered")
    return {"message": "Registered. Admin approval is needed before posting jobs."}

@app.post("/api/auth/login")
def login(f: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)):
    u = db.scalar(select(m.User).where(m.User.email == f.username.lower()))
    if not u or not auth.check_password(f.password, u.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"access_token": auth.make_token(u.id), "token_type": "bearer", "role": u.role}

@app.get("/api/jobs")
def jobs(q: str = "", location: str = "", type: str = "", db=Depends(get_db)):
    st = select(m.Job).join(m.Job.owner).where(m.User.approved).order_by(m.Job.id.desc())
    if q:
        st = st.where(or_(*(c.icontains(q, autoescape=True) for c in (m.Job.title, m.User.company, cast(m.Job.tags, String)))))
    if location:
        st = st.where(m.Job.location.icontains(location, autoescape=True))
    if type:
        st = st.where(m.Job.type == type)
    return [job_out(j) for j in db.scalars(st.limit(100))]

@app.post("/api/jobs", status_code=201)
def create_job(d: s.JobIn, u=Depends(auth.current_user), db=Depends(get_db)):
    if not u.approved or u.role != "recruiter":
        raise HTTPException(403, "Your company is not approved yet")
    j = m.Job(owner_id=u.id, **d.model_dump())
    db.add(j)
    db.commit()
    return job_out(j)

@app.get("/api/my/jobs")
def my_jobs(u=Depends(auth.current_user), db=Depends(get_db)):
    return [job_out(j) for j in db.scalars(select(m.Job).where(m.Job.owner_id == u.id))]

@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, u=Depends(auth.current_user), db=Depends(get_db)):
    job = own_job(job_id, u, db)
    for a in db.scalars(select(m.Application).where(m.Application.job_id == job_id)):
        if a.resume:
            (UPLOADS / a.resume).unlink(missing_ok=True)
    db.delete(job)
    db.commit()

@app.post("/api/jobs/{job_id}/apply", status_code=201)
def apply(job_id: int, name: str = Form(min_length=2, max_length=80), email: EmailStr = Form(),
          note: str = Form("", max_length=1000), resume: UploadFile = File(), db=Depends(get_db)):
    job = db.get(m.Job, job_id)
    if not job or not job.owner.approved:
        raise HTTPException(404, "Job not found")
    data = resume.file.read(2_000_001)
    if len(data) > 2_000_000 or not data.startswith(b"%PDF"):
        raise HTTPException(400, "Resume must be a PDF up to 2 MB")
    file, code = secrets.token_hex(16) + ".pdf", secrets.token_urlsafe(9)
    db.add(m.Application(job_id=job_id, name=name, email=email.lower(), note=note, resume=file, code=code))
    save(db, "You have already applied for this job")
    (UPLOADS / file).write_bytes(data)
    return {"code": code}

@app.get("/api/track/{code}")
def track(code: str, db=Depends(get_db)):
    a = db.scalar(select(m.Application).where(m.Application.code == code))
    if not a:
        raise HTTPException(404, "No application with this code")
    return {"job": db.get(m.Job, a.job_id).title, "status": a.status}

@app.get("/api/jobs/{job_id}/applications")
def applications(job_id: int, u=Depends(auth.current_user), db=Depends(get_db)):
    own_job(job_id, u, db)
    rows = db.scalars(select(m.Application).where(m.Application.job_id == job_id))
    return [dict(id=a.id, name=a.name, email=a.email, note=a.note, status=a.status,
                 next=NEXT.get(a.status, [])) for a in rows]

def own_application(app_id, u, db):
    a = db.get(m.Application, app_id)
    if not a:
        raise HTTPException(404, "Application not found")
    own_job(a.job_id, u, db)
    return a

@app.patch("/api/applications/{app_id}")
def set_status(app_id: int, d: s.StatusIn, u=Depends(auth.current_user), db=Depends(get_db)):
    a = own_application(app_id, u, db)
    if d.status not in NEXT.get(a.status, []):
        raise HTTPException(409, "This status change is not allowed")
    a.status = d.status
    db.commit()
    return {"status": a.status}

@app.get("/api/applications/{app_id}/resume")
def get_resume(app_id: int, u=Depends(auth.current_user), db=Depends(get_db)):
    return FileResponse(UPLOADS / own_application(app_id, u, db).resume, filename="resume.pdf")

@app.get("/api/admin/pending")
def pending(u=Depends(admin), db=Depends(get_db)):
    rows = db.scalars(select(m.User).where(m.User.role == "recruiter", ~m.User.approved))
    return [dict(id=r.id, company=r.company, email=r.email) for r in rows]

@app.post("/api/admin/approve/{user_id}")
def approve(user_id: int, u=Depends(admin), db=Depends(get_db)):
    r = db.get(m.User, user_id)
    if not r:
        raise HTTPException(404, "User not found")
    r.approved = True
    db.commit()
    return {"ok": True}

@app.get("/api/stats")
def stats(db=Depends(get_db)):
    live = select(func.count(m.Job.id)).join(m.Job.owner).where(m.User.approved)
    return {"jobs": db.scalar(live),
            "companies": db.scalar(select(func.count(func.distinct(m.User.company))).where(m.User.approved, m.User.role == "recruiter")),
            "candidates": db.scalar(select(func.count(func.distinct(m.Application.email))))}

from .portal import router
app.include_router(router)
app.mount("/", StaticFiles(directory="static", html=True), name="static")
