# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""仅用已有片段、配音和字幕重新导出；保留原成片并保存可追溯项目修订。

Reexport existing clips, narration and subtitles only; retain the original film and save
traceable project revisions.
"""
import argparse
import asyncio
import json

from app.config.settings import Settings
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
        episode = next(e for e in project.episodes if e.script.number == number)
        old_output = dict(episode.output)
        if not old_output.get("subtitles_burned"):
            raise ValueError("该集没有烧录字幕，无需修复")
        if project.brief.delivery.subtitles != "zh":
            raise ValueError("该脚本仅修复中文字幕，请使用系统重新导出翻译字幕")
        backup = settings.data_dir / "backups" / f"subtitle-export-{project.id}-{project.revision}"
        backup.mkdir(parents=True, exist_ok=True)
        (backup / "project.json").write_text(project.model_dump_json(indent=2), encoding="utf-8")
        draft = episode.model_copy(deep=True)
        for issue in old_output.get("quality_issues", []):
            if issue.get("kind") == "subtitle":
                next(s for s in draft.shots if s.id == issue["shot_id"]).clip["subtitle_review"] = True
        # 不请求生成或翻译；中文字幕原文和已校准原声字幕直接复用。
        # No generation or translation requests; directly reuse original Chinese subtitles and calibrated
        # native-audio subtitles.
        output = await service.media.edit(draft, project.brief)
        output.update(quality_status=old_output.get("quality_status", "ready"),
                      quality_issues=old_output.get("quality_issues", []),
                      subtitle_repair={"previous_file": old_output["file"], "at": now()})
        current = service.project(project_id)
        if current.revision != project.revision:
            raise ValueError("重新导出期间项目发生修改；新成片已保留，请重新运行修复")
        episode.output = output
        service.save(project)
        print(json.dumps({"project_id": project.id, "episode": number, "revision": project.revision,
                          "output": output, "backup": str(backup),
                          "video_path": str(service.media.path(output["file"]))}, ensure_ascii=False, indent=2))
    finally:
        await repository.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--episode", type=int, default=1)
    args = parser.parse_args()
    asyncio.run(repair(args.project, args.episode))
