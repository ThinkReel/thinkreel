# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Restore original clip audio lost by an export with empty narration, without model calls."""
import argparse
import asyncio
import json

from app.config.settings import Settings
from app.domain.narration import audio_source
from app.persistence.production_store import ProductionStore
from app.persistence.repository import create_repository
from app.server.service.production_service import ProductionService
from app.utils.time import now


async def repair(project_id, number):
    settings = Settings()
    repository = create_repository(settings)
    service = ProductionService(ProductionStore(repository), settings)
    try:
        project = service.project(project_id)
        service.editable(project)
        episode = service.episode(project, number)
        if project.brief.native_audio or not episode.shots or any(
                shot.narration.strip() or audio_source(shot, project.brief) != "voiceover"
                for shot in episode.shots):
            raise ValueError("仅修复整集空旁白的后期配音导出；不会请求配音、翻译或原声识别")
        old_output = dict(episode.output)
        backup = settings.data_dir / "backups" / f"empty-narration-export-{project.id}-{project.revision}"
        backup.mkdir(parents=True, exist_ok=True)
        (backup / "project.json").write_text(project.model_dump_json(indent=2), encoding="utf-8")
        issues = await service.prepare_export_audio(project, episode)
        output = await service.media.edit(episode.model_copy(deep=True), project.brief)
        output.update(quality_status="review", quality_issues=issues,
                      audio_repair={"previous_file": old_output.get("file"), "at": now()})
        current = service.project(project_id)
        service.editable(current)
        if current.revision != project.revision:
            raise ValueError("合成期间项目已修改；新媒体已保留，未替换当前成片")
        episode.output = output
        episode.preflight.pop("export_issue", None)
        service.save(project)
        print(json.dumps({"project_id": project.id, "episode": number, "output": output,
                          "backup": str(backup), "video_path": str(service.media.path(output["file"]))},
                         ensure_ascii=False, indent=2))
    finally:
        await repository.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--episode", type=int, default=1)
    args = parser.parse_args()
    asyncio.run(repair(args.project, args.episode))
