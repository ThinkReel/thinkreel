"""Restore a backed-up previous preview without reverting narration edits or generating media."""
import argparse
import asyncio
import json
from pathlib import Path

from app.config.settings import Settings
from app.domain import Project
from app.persistence.production_store import ProductionStore
from app.persistence.repository import create_repository
from app.server.service.production_service import ProductionService


async def restore(args):
    settings = Settings()
    repository = create_repository(settings)
    service = ProductionService(ProductionStore(repository), settings)
    try:
        original = Project.model_validate_json(Path(args.backup).read_text(encoding="utf-8"))
        current = service.project(original.id)
        service.editable(current)
        episode = service.episode(current, args.episode)
        old = service.episode(original, args.episode)
        if episode.output or not old.output.get("file"):
            raise ValueError("当前已有导出或备份没有成片，未覆盖")
        if [(s.id, s.clip) for s in episode.shots] != [(s.id, s.clip) for s in old.shots]:
            raise ValueError("镜头已改变，不能恢复旧预览")
        await service.media.path_async(old.output["file"])
        backup = Path(args.backup).parent / f"before-preview-restore-{current.revision}.json"
        backup.write_text(current.model_dump_json(indent=2), encoding="utf-8")
        episode.output = dict(old.output)
        service.mark_export_pending(episode)
        service.save(current)
        print(json.dumps({"project_id": current.id, "preview": episode.output["file"],
                          "pending_reexport": True, "backup": str(backup)}, ensure_ascii=False, indent=2))
    finally:
        await repository.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", required=True)
    parser.add_argument("--episode", type=int, default=1)
    asyncio.run(restore(parser.parse_args()))
