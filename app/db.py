# Copyright (c) 2026 Pardeep. All rights reserved.
import os
from sqlalchemy import String, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True, pool_recycle=1800)
Session = sessionmaker(engine)

class Base(DeclarativeBase):
    type_annotation_map = {str: String(255)}  # MariaDB needs VARCHAR lengths

def get_db():
    with Session() as db:
        yield db
