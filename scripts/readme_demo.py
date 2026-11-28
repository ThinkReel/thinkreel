# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""按照 README 探索隔离的离线工作室项目，不调用付费服务。

Explore an isolated offline studio project from the README; no paid calls.
"""
import asyncio
import argparse
from contextlib import asynccontextmanager
from pathlib import Path
import tempfile
from unittest.mock import patch

import uvicorn

from app.config.settings import Settings
from app.domain import Decision, Stage, Submit
from app.server.bootstrap import create_app
from app.server.request.production_request import Brief


async def wait_job(service, job):
    async with asyncio.timeout(60):
        while True:
            value = service.storage.get("jobs", job["id"])
            if value["status"] == "succeeded":
                return
            if value["status"] not in {"queued", "running"}:
                raise RuntimeError(f"Offline demo job failed: {value['status']}")
            await asyncio.sleep(0.05)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=("zh", "en"), default="zh")
    parser.add_argument("--port", type=int, default=18099)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    temporary_root = root / "data/tmp"
    temporary_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="readme-demo-", dir=temporary_root) as directory, \
            patch.dict("os.environ", {"LOG_FILE": str(Path(directory) / "logs/app.log")}):
        settings = Settings(data_dir=directory, mode="mock", config=root / "examples/mock-studio.yaml")
        settings.api_token = ""
        app = create_app(settings)
        original_lifespan = app.router.lifespan_context

        @asynccontextmanager
        async def lifespan(app):
            async with original_lifespan(app):
                service = app.state.service
                brief_file = "brief.en.json" if args.language == "en" else "brief.json"
                brief = Brief.model_validate_json((root / "examples" / brief_file).read_text())
                project = service.create(brief)
                await wait_job(service, service.submit(project.id, Submit(stage=Stage.SCRIPT), "demo-script"))
                project = service.project(project.id)
                service.select_script(project.id, project.candidates[0].id)
                await wait_job(service, service.submit(project.id, Submit(stage=Stage.AUTO), "demo-assets"))
                for asset in service.project(project.id).assets:
                    service.decide_asset(project.id, asset.id, Decision(approved=True))
                await wait_job(service, service.submit(
                    project.id, Submit(stage=Stage.AUTO, episode_numbers=[1]), "demo-storyboard"))
                session = await app.state.chat.sessions.create_session(
                    name="The Last Light · Offline demo" if args.language == "en" else "最后一盏灯 · 离线演示",
                    model_code="deepseek")
                await app.state.chat.sessions.update_session(session["id"], project_id=project.id,
                    content_language=args.language,
                    shot_seconds=brief.shot_seconds, delivery=brief.delivery.model_dump())
                yield

        app.router.lifespan_context = lifespan
        uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
