import argparse
import asyncio

from sqlalchemy import inspect, text

from garda_test_technique.core.database import engine


async def run_drop(confirmed: bool) -> None:
    try:
        async with engine.begin() as connection:
            schema = await connection.scalar(text("SELECT current_schema()"))
            if not isinstance(schema, str):
                raise TypeError("Expected a current PostgreSQL schema name.")
            tables = await connection.run_sync(
                lambda sync_connection: inspect(sync_connection).get_table_names(
                    schema=schema
                )
            )
            print(
                f"Target: {engine.url.host}:{engine.url.port}/"
                f"{engine.url.database}, schema {schema}"
            )
            if not tables:
                print("No tables to drop.")
                return
            print("Tables: " + ", ".join(tables))
            if not confirmed:
                print(
                    "Preview only. Pass --yes to drop these tables and all their data."
                )
                return

            # Quote discovered names as identifiers, not SQL values. Dropping all
            # tables together handles their mutual foreign-key dependencies.
            preparer = connection.dialect.identifier_preparer
            qualified_names = ", ".join(
                f"{preparer.quote_schema(schema)}.{preparer.quote(table)}"
                for table in tables
            )
            await connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            await connection.exec_driver_sql(f"DROP TABLE {qualified_names}")
        print(
            f"Dropped {len(tables)} tables. Run 'uv run alembic upgrade head' to rebuild."
        )
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Drop all tables and their data in the configured PostgreSQL database's "
            "current schema, including alembic_version. Defaults to preview only."
        )
    )
    parser.add_argument("--yes", action="store_true", help="Confirm table deletion.")
    args = parser.parse_args()
    asyncio.run(run_drop(confirmed=args.yes))


if __name__ == "__main__":
    main()
