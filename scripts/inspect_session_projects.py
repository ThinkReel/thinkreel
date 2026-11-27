"""Recover and list only projects with persisted membership evidence in a session."""
import argparse
import asyncio
import json

from app.config.settings import Settings
from app.memory.session_manager import SessionManager
from app.persistence.production_store import ProductionStore
from app.persistence.repository import create_repository
from app.server.service.production_service import ProductionService
from app.server.service.session_project_service import SessionProjectService


async def inspect(session_id):
    settings = Settings()
    repository = create_repository(settings)
    try:
        service = ProductionService(ProductionStore(repository), settings)
        history = SessionProjectService(SessionManager(repository), service)
        print(json.dumps(await history.list(session_id), ensure_ascii=False, indent=2))
    finally:
        await repository.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True)
    asyncio.run(inspect(parser.parse_args().session))
