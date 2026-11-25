# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

from uuid import uuid4


def gen_session_message_content_id(
    session_id: str,
    message_id: str,
    message_type: str,
) -> str:
    """生成会话消息内容ID

    Generate a session message content ID.
    """
    return f"content_{session_id}_{message_id}_{message_type}"


def generate_prefixed_uuid(prefix: str) -> str:
    return f"{prefix}_{uuid4()}"
