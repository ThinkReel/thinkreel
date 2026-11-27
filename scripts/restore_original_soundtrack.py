"""Recompose existing clips + ready narration + existing bilingual SRT without model calls."""
import argparse
import asyncio
import json
import re

from app.config.settings import Settings
from app.domain.narration import needs_voice
from app.persistence.production_store import ProductionStore
from app.persistence.repository import create_repository
from app.server.service.production_service import ProductionService
from app.utils.time import now


async def restore(args):
    settings = Settings()
    repository = create_repository(settings)
    service = ProductionService(ProductionStore(repository), settings)
    try:
        project = service.project(args.project)
        service.editable(project)
        episode = service.episode(project, args.episode)
        if project.brief.native_audio or not episode.output.get("file"):
            raise ValueError("仅恢复已有后期配音成片的原镜头音轨")
        narrations = [shot for shot in episode.shots if needs_voice(shot, project.brief)]
        if not narrations or any(not shot.voice.get("file") for shot in narrations):
            raise ValueError("必须已有可复用的旁白配音，不在本脚本中请求模型")
        old_output = dict(episode.output)
        texts = {}
        if project.brief.delivery.subtitles != "none":
            srt = await service.media.path_async(old_output["subtitles"])
            blocks = re.split(r"\r?\n\s*\r?\n", srt.read_text(encoding="utf-8").strip())
            lines = [block.splitlines()[2:] for block in blocks]
            if len(lines) != len(narrations) or any(not line for line in lines):
                raise ValueError("现有字幕不能逐镜匹配，请检查后再恢复")
            for shot, line in zip(narrations, lines, strict=True):
                text = "\n".join(line)
                if shot.narration not in line:
                    raise ValueError("字幕与当前旁白不一致，不能复用旧字幕")
                texts[shot.id] = text
        info = {"project_id": project.id, "episode": args.episode, "revision": project.revision,
                "previous_file": old_output["file"], "shots": len(episode.shots),
                "original_audio": [], "reused_voices": len(narrations), "reused_subtitles": len(texts)}
        for shot in episode.shots:
            path = await service.media.path_async(shot.clip["file"])
            info["original_audio"].append(bool(re.search(r"Stream .*Audio:", await service.media.probe(path))))
        if not all(info["original_audio"]):
            raise ValueError("部分原镜头没有音轨，无法恢复所有镜头背景音")
        if not args.apply:
            print(json.dumps(info, ensure_ascii=False, indent=2))
            return
        backup = settings.data_dir / "backups" / f"original-soundtrack-{project.id}-{project.revision}"
        backup.mkdir(parents=True, exist_ok=True)
        (backup / "project.json").write_text(project.model_dump_json(indent=2), encoding="utf-8")
        candidate = project.brief.model_copy(update={"preserve_original_audio": True})
        output = await service.media.edit(episode.model_copy(deep=True), candidate, subtitle_texts=texts)
        output.update(quality_status=old_output.get("quality_status", "ready"),
                      quality_issues=old_output.get("quality_issues", []),
                      audio_repair={"previous_file": old_output["file"], "at": now(),
                                    "preserved_original_audio": True})
        current = service.project(project.id)
        service.editable(current)
        if current.revision != project.revision:
            raise ValueError(f"合成期间项目已修改；新媒体 {output['file']} 已保留，未覆盖当前成片")
        assert output["seconds"] == sum(s.duration for s in episode.shots)
        if texts:
            restored = service.media.path(output["subtitles"]).read_text(encoding="utf-8")
            assert all(text in restored for text in texts.values())
        assert output["audio_source"] == "original_with_voiceover"
        project.brief = candidate
        episode.output = output
        episode.preflight.pop("export_issue", None)
        service.save(project)
        saved = service.project(project.id)
        assert [(s.clip, s.voice, s.narration) for s in saved.episodes[args.episode - 1].shots] == [
            (s.clip, s.voice, s.narration) for s in episode.shots]
        print(json.dumps({**info, "output": output["file"], "subtitles": output.get("subtitles"),
                          "seconds": output["seconds"], "backup": str(backup),
                          "video_path": str(service.media.path(output["file"]))},
                         ensure_ascii=False, indent=2))
    finally:
        await repository.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--episode", type=int, default=1)
    parser.add_argument("--apply", action="store_true")
    asyncio.run(restore(parser.parse_args()))
