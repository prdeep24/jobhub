# Copyright (c) 2026 Pardeep. All rights reserved.
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field

class Register(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    company: str = Field(min_length=2, max_length=80)

class JobIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=80)
    type: Literal["Remote", "Hybrid", "On-site"]
    salary: str = Field(max_length=40)
    tags: list[str] = Field(default=[], max_length=10)

class JobOut(JobIn):
    id: int
    company: str
    created_at: datetime

class ApplyIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    resume: str = Field(default="", max_length=300)
    note: str = Field(default="", max_length=1000)

class ApplicationOut(ApplyIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    created_at: datetime

class StatusIn(BaseModel):
    status: Literal["shortlisted", "interview", "offered", "hired", "rejected"]
