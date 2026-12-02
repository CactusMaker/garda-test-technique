import argparse
import asyncio
from pathlib import Path

from garda_test_technique.core.database import engine, session_factory
from garda_test_technique.repositories.json.scheduling import JsonSchedulingRepository

from .import_scheduling import import_scheduling_data


async def run_import(path: Path) -> None:
    try:
        data = await JsonSchedulingRepository(path).load_snapshot()
        async with session_factory() as session:
            counts = await import_scheduling_data(data, session)
        print("Import committed successfully:")
        for table, count in counts.items():
            print(f"  {table}: {count}")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import scheduling JSON into empty PostgreSQL tables."
    )
    parser.add_argument("path", nargs="?", type=Path, default=Path("data/data.json"))
    args = parser.parse_args()
    asyncio.run(run_import(Path(args.path)))


if __name__ == "__main__":
    main()
