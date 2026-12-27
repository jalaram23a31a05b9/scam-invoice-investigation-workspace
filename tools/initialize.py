"""Initialize only the Compose database. Managed databases use an existing role."""

import os

from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def main():
    runtime = make_url(os.environ["DATABASE_URL"])
    admin = make_url(os.environ["ADMIN_URL"])
    if runtime.username != "reviewapp" or runtime.host != "db" or admin.host != "db":
        raise RuntimeError("Local Compose database expected.")
    with create_engine(admin, hide_parameters=True).begin() as connection:
        if not connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname='reviewapp'")):
            with connection.connection.driver_connection.cursor() as cursor:
                cursor.execute(
                    sql.SQL(
                        "CREATE ROLE reviewapp LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD {}"
                    ).format(sql.Literal(runtime.password))
                )
    command.upgrade(Config("alembic.ini"), "head")


if __name__ == "__main__":
    main()
