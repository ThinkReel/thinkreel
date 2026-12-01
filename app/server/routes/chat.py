# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from fastapi import Header
from fastapi.responses import StreamingResponse
from app.server.request.chat_request import ChatRequest, SessionCreate, SessionUpdate, ChatAction, StreamResume
from app.server.routes.parameters import ResourceId
from app.storage.local_store import Conflict
from app.domain import chat_commands
from app.server.request.chat_request import ProjectSwitch, ModelPreferences


def register(router, service, chat):
    @router.post("/api/sessions/{id}/projects", summary="查询会话内项目列表")
    async def session_projects(id: ResourceId):
        return await chat.session_projects.list(id)

    @router.post("/api/sessions/{id}/projects/switch", summary="切回会话内已有项目")
    async def switch_project(id: ResourceId, body: ProjectSwitch):
        return await chat.switch_project(id, body.project_id)

    @router.post(
        "/api/models",
        summary="查询模型目录",
        description="返回模型类型、价格及可选能力，不返回密钥。",
    )
    def models():
        return {"mode": service.settings.mode, "models": service.settings.public_models()}

    @router.post(
        "/api/skills",
        summary="查询短视频技能",
        description="列出 ThinkReel 可使用的短视频制作与优化技能。",
    )
    def skills():
        return chat.skills()

    @router.post(
        "/api/sessions",
        status_code=201,
        summary="创建会话",
        description="选择文本模型并持久化会话。",
    )
    async def create_session(body: SessionCreate):
        chat.select_model(body.model)
        return await chat.sessions.create_session(name=body.name, model_code=body.model)

    @router.post(
        "/api/sessions/list",
        summary="查询会话列表",
        description="返回当前用户保存的会话。",
    )
    async def sessions():
        return await chat.sessions.list_sessions()

    @router.post("/api/sessions/{id}/update", summary="修改对话名称或置顶状态",
                 description="保存名称和置顶状态，返回更新后的会话与 revision；正在响应时返回 409。")
    async def update_session(id: ResourceId, body: SessionUpdate):
        return await chat.update_session(id, **body.model_dump(exclude_unset=True))

    @router.post("/api/sessions/{id}/models", summary="保存会话模型偏好",
                 description="同步保存会话和当前项目模型，未提交视频按新模型重建请求，已提交媒体保留；不调用模型。")
    async def model_preferences(id: ResourceId, body: ModelPreferences):
        options = body.model_dump(include={"resolution", "voice_id", "delivery"}, exclude_unset=True)
        if options.get("delivery") is None:
            options.pop("delivery", None)
        return await chat.save_model_preferences(id, body.model, body.model_overrides, options)

    @router.post("/api/sessions/{id}/delete", summary="删除会话",
                 description="删除对话历史和回答事件；保留制作项目和媒体。正在响应时返回 409。")
    async def delete_session(id: ResourceId):
        await chat.delete_session(id)
        return {"id": id, "deleted": True}

    @router.post(
        "/api/sessions/{id}",
        summary="查询会话详情",
        description="返回历史消息、正在生成的回答和 active_streams；文本与游标配套，打开窗口可按 MessageId 续接。",
    )
    async def session(id: ResourceId):
        return {**await chat.snapshot(id), **await chat.conversations.view(id)}

    async def resolve_turn(id, body):
        await chat.sessions.get_session(id)
        if body.message_id:
            turn = await chat.sessions.get_message_turn(id, body.message_id)
            if body.request_id and turn["request"]["request_id"] != body.request_id:
                raise Conflict("MessageId 与 RequestId 不匹配")
            return turn
        return await chat.repository.get("chat_turns", f"{id}:{body.request_id}")

    @router.post(
        "/api/sessions/{id}/chat",
        summary="发送创作消息",
        description="SSE 流式事件；相同 RequestId 可在运行中重连，FromIndex 为下一条事件索引。",
    )
    async def talk(id: ResourceId, body: ChatRequest,
                   last_event_id: int | None = Header(default=None, ge=0)):
        if last_event_id is not None:
            body.from_index = last_event_id
        replay, queue = await chat.prepare(id, chat_commands.ChatRequest.model_validate(body.model_dump()))
        return StreamingResponse(
            chat.stream(replay, queue),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @router.post("/api/sessions/{id}/chat/resume", summary="续接聊天事件",
                 description="按 MessageId 续接已有回答，兼容 RequestId；不重新执行模型或工具。")
    async def resume(id: ResourceId, body: StreamResume):
        turn = await resolve_turn(id, body)
        subscription = await chat.streams.resume_stream_task(turn["id"], body.from_index)
        return StreamingResponse(chat.stream(None, subscription), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @router.post("/api/sessions/{id}/chat/status", summary="查询聊天流状态",
                 description="按 MessageId 查询运行状态和持久事件数量，next_index 可作为续接游标。")
    async def stream_status(id: ResourceId, body: StreamResume):
        turn = await resolve_turn(id, body)
        return {**await chat.streams.get_task_status(turn["id"]),
                "message_id": chat.sessions.turn_message_id(turn)}

    @router.post(
        "/api/sessions/{id}/actions",
        summary="执行制作确认",
        description="确认剧本、素材、分镜或继续制作；assets_confirm 携带 AssetIds 一次确认指定素材。返回 action_notice；操作单独存档，不追加聊天消息。",
    )
    async def action(id: ResourceId, body: ChatAction):
        return await chat.action(id, chat_commands.ChatAction.model_validate(body.model_dump()))
