import asyncio
import os
from uuid import uuid4

import pytest
from sqlalchemy import Column, MetaData, Table, Text, inspect
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateSchema, CreateTable, DropSchema

from garda_test_technique.core.database import database_url
from garda_test_technique.repositories.postgres import Base
from scripts.drop_tables import __main__ as drop_script

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to use PostgreSQL with temporary test schemas.",
)


def test_drop_tables_preview_rollback_and_deletion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def exercise() -> None:
        schema = f"test_{uuid4().hex}"
        admin_engine = create_async_engine(database_url, poolclass=NullPool)
        test_engine = create_async_engine(
            database_url,
            poolclass=NullPool,
            connect_args={"server_settings": {"search_path": schema}},
        )
        monkeypatch.setattr(drop_script, "engine", test_engine)
        async with admin_engine.begin() as connection:
            await connection.execute(CreateSchema(schema))
        try:
            async with test_engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
                for table_name in ('table " with spaces', "alembic_version"):
                    await connection.execute(
                        CreateTable(
                            Table(
                                table_name,
                                MetaData(),
                                Column("id", Text, primary_key=True),
                            )
                        )
                    )
                await connection.exec_driver_sql(
                    "CREATE VIEW agent_names AS SELECT name FROM agents"
                )

            await drop_script.run_drop(confirmed=False)
            async with test_engine.connect() as connection:
                tables = await connection.run_sync(
                    lambda sync: inspect(sync).get_table_names(schema=schema)
                )
                assert len(tables) == 8

            # A dependent view prevents deletion and leaves all tables intact.
            with pytest.raises(DBAPIError):
                await drop_script.run_drop(confirmed=True)
            async with test_engine.begin() as connection:
                tables = await connection.run_sync(
                    lambda sync: inspect(sync).get_table_names(schema=schema)
                )
                assert len(tables) == 8
                await connection.exec_driver_sql("DROP VIEW agent_names")

            await drop_script.run_drop(confirmed=True)
            async with test_engine.connect() as connection:
                assert (
                    await connection.run_sync(
                        lambda sync: inspect(sync).get_table_names(schema=schema)
                    )
                    == []
                )
            # Repeating the command on an empty schema is harmless.
            await drop_script.run_drop(confirmed=True)
        finally:
            await test_engine.dispose()
            async with admin_engine.begin() as connection:
                await connection.execute(DropSchema(schema, cascade=True))
            await admin_engine.dispose()

    asyncio.run(exercise())
