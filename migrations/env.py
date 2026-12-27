import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from alembic import context
from api.models import Base

load_dotenv()
with create_engine(
    os.environ["ADMIN_URL"], hide_parameters=True
).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
