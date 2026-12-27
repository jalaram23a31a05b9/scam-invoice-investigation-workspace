import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

load_dotenv()
engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=3,
    hide_parameters=True,
)
Session = sessionmaker(engine, expire_on_commit=False)


def database():
    with Session() as session:
        yield session


def scope(db, wid):
    db.execute(text("SELECT set_config('review.scope',:w,true)"), {"w": str(wid)})
