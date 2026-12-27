import os
from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine
from api.models import Base

load_dotenv()
if context.is_offline_mode():
    context.configure(
        dialect_name="postgresql",
        target_metadata=Base.metadata,
        literal_binds=True,
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(os.environ["ADMIN_URL"], hide_parameters=True).connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
