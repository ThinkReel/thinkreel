"""Recover an accidentally switched session and save narration, without model calls."""
import argparse
import asyncio
import json
from pathlib import Path

from app.config.settings import Settings
from app.domain import EpisodeNarrationUpdate
from app.domain.narration import estimate_narration, voice_window
from app.memory.session_manager import SessionManager
from app.persistence.production_store import ProductionStore
from app.persistence.repository import create_repository
from app.server.service.production_service import ProductionService


async def repair(args):
    settings = Settings()
    repository = create_repository(settings)
    service = ProductionService(ProductionStore(repository), settings)
    sessions = SessionManager(repository)
    try:
        session = await sessions.get_session(args.session)
        if session["project_id"] != args.expected_current:
            raise ValueError("会话关联已变化，未执行恢复")
        project = service.project(args.project)
        previous = service.project(args.expected_current)
        for item in (project, previous):
            service.editable(item)
        turns = await repository.query("chat_turns", filters={"session_id": args.session, "status": "running"})
        if turns:
            raise ValueError("会话仍在执行，请等待本轮结束")
        episode = service.episode(project, args.episode)
        body = EpisodeNarrationUpdate.model_validate_json(Path(args.narration_json).read_text(encoding="utf-8"))
        by_id = {shot.id: shot for shot in episode.shots}
        if {item.shot_id for item in body.shots} != set(by_id):
            raise ValueError("恢复稿必须包含目标集全部镜头")
        for item in body.shots:
            if estimate_narration(item.narration, voice_window(by_id[item.shot_id]))["estimate_status"] == "over":
                raise ValueError(f"恢复稿预计超时：{item.shot_id}")
        result = {"session_id": args.session, "current_project_id": previous.id,
                  "restored_project_id": project.id, "episode": args.episode,
                  "clips": sum(bool(shot.clip) for shot in episode.shots),
                  "narration_lines": len(body.shots), "voice_id": project.brief.voice_id,
                  "subtitles": body.subtitles, "applied": False}
        if args.apply:
            backup = settings.data_dir / "backups" / f"postproduction-session-{args.session}-{session['revision']}"
            backup.mkdir(parents=True, exist_ok=False)
            (backup / "session.json").write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")
            (backup / "original-project.json").write_text(project.model_dump_json(indent=2), encoding="utf-8")
            (backup / "switched-project.json").write_text(previous.model_dump_json(indent=2), encoding="utf-8")
            (backup / "narration.json").write_text(body.model_dump_json(indent=2), encoding="utf-8")
            edited = service.update_episode_narration(project.id, args.episode, body)
            await sessions.update_session(args.session, project_id=project.id,
                voiceover=edited.brief.voiceover, delivery=edited.brief.delivery.model_dump())
            service.save_note(project.id, "quality",
                f"已恢复误切换会话，并写入第{args.episode}集旁白与字幕设置。"
                "保留原视频、镜头顺序和素材。本次未调用模型或提交合成；"
                "需沿用已确认且可用的声线，重新合成后试听。恢复前成片地址见恢复备份。" + args.note)
            result.update(applied=True, backup=str(backup), project_revision=edited.revision)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        await repository.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--expected-current", required=True)
    parser.add_argument("--episode", type=int, default=1)
    parser.add_argument("--narration-json", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--note", default="")
    asyncio.run(repair(parser.parse_args()))
