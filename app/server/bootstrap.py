# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""应用装配和生命周期；请求/路由/中间件均在 server 层。

Application assembly and lifecycle; requests, routes and middleware belong to the server layer.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agent.chat_runtime import ChatRuntime
from app.config.logging_config_loader import setup_logging
from app.server.controllers import register_routes
from app.server.middleware import configure_http
from app.server.service.production_service import ProductionService
from app.config.settings import Settings
from app.persistence.repository import create_repository
from app.persistence.production_store import ProductionStore
from app.server.worker import Worker


def create_app(settings=None):
    settings = settings or Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    repository = create_repository(settings)
    service = ProductionService(ProductionStore(repository), settings)
    worker, chat = Worker(service), ChatRuntime(service, repository=repository)
    service.worker = worker

    @asynccontextmanager
    async def lifespan(app):
        setup_logging(settings.data_dir / "logs/app.log")
        try:
            worker.start()
            await chat.start()
            yield
        finally:
            try:
                await worker.stop()
            finally:
                await chat.close()

    app = FastAPI(title="ThinkReel 短视频制作 Agent", version="2.0.0", lifespan=lifespan)
    app.state.service, app.state.chat, app.state.worker = service, chat, worker
    register_routes(app, service, chat, configure_http(app, settings))
    return app
