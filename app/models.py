# Copyright (c) 2026 Pardeep. All rights reserved.
from datetime import datetime, timezone
from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

now = lambda: datetime.now(timezone.utc).replace(tzinfo=None)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    company: Mapped[str]
    role: Mapped[str] = mapped_column(default="recruiter")
    approved: Mapped[bool] = mapped_column(default=False)

class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str]
    location: Mapped[str]
    type: Mapped[str]
    salary: Mapped[str]
    tags: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=now)
    owner: Mapped[User] = relationship()

class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", "email"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    name: Mapped[str]
    email: Mapped[str]
    resume: Mapped[str]
    note: Mapped[str] = mapped_column(String(1000))
    code: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(default="applied")
    created_at: Mapped[datetime] = mapped_column(default=now)
