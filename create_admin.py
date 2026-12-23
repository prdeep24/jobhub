# Copyright (c) 2026 Pardeep. All rights reserved.
import os
from app import auth, models as m
from app.db import Base, Session, engine

Base.metadata.create_all(engine)
with Session() as db:
    email, pw = os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"]
    assert len(pw) >= 8, "Password too short"
    if db.query(m.User).filter_by(role="admin").first():
        raise SystemExit("Admin already exists")
    db.add(m.User(email=email, company="JobHub", role="admin", approved=True, password_hash=auth.hash_password(pw)))
    db.commit()
