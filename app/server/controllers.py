# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""路由装配：控制器只处理 HTTP，业务规则由 service 层负责。

Route assembly: controllers handle HTTP only; services own business rules.
"""
from fastapi import APIRouter
from fastapi.staticfiles import StaticFiles

from app.server.routes import chat, files, production, system
from app.server.public_response import PublicRoute


def register_routes(app, service, runtime, secured):
    for module in (system, chat, production, files):
        router = APIRouter(route_class=PublicRoute)
        module.register(router, service, runtime)
        app.include_router(router, dependencies=[] if module is system else secured)
    files.register_playback(app, service)
    app.mount("/assets", StaticFiles(directory=system.STATIC / "assets"), name="assets")
