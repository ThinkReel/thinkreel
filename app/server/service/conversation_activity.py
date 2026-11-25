# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""旧界面操作消息的只读折叠；真实聊天和附件原样保留。

Read-only folding of legacy UI operation messages; retain real chats and attachments unchanged.
"""
import re

LEGACY_ACTION = re.compile(r"^界面操作：(script|asset|storyboard|continue) (\S*) ?(.*)$", re.S)
ACKNOWLEDGEMENTS = {
    "script": {"已选择剧本。": True},
    "asset": {"已确认参考素材。": True, "已记录素材修改要求。": False},
    "storyboard": {"已确认分镜。": True, "已记录分镜修改要求。": False},
}


def fold_legacy_actions(messages, chat_user_ids):
    visible, activity = [], []
    index = 0
    while index < len(messages):
        message = messages[index]
        content = message.get("content")
        match = LEGACY_ACTION.fullmatch(content.get("user_input", "") if isinstance(content, dict) else "")
        following = messages[index + 1] if index + 1 < len(messages) else None
        if (match and following and message["role"] == "user" and following["role"] == "assistant"
                and message["id"] not in chat_user_ids and not message.get("attachments")
                and not following.get("attachments")):
            action, target, feedback = match.groups()
            content = following.get("content")
            reply = content.get("response_content", "") if isinstance(content, dict) else ""
            approved = ACKNOWLEDGEMENTS.get(action, {}).get(reply)
            if action == "continue" and re.fullmatch(r"已提交制作任务：[A-Za-z0-9_-]+", reply):
                approved = True
            if approved is not None:
                activity.append({"id": message["id"], "action": action, "target_id": target,
                                 "feedback": feedback, "approved": approved, "status": "finished",
                                 "text": "已提交制作任务" if action == "continue" else reply.rstrip("。"),
                                 "at": message["created_at"], "legacy": True})
                index += 2
                continue
        visible.append(message)
        index += 1
    return visible, activity
