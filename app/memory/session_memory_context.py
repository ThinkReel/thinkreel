# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

class SessionMemoryContext:

    def __init__(self, memory_context: str = "", chat_history_context: str = ""):
        self._memory_context = memory_context
        self._chat_history_context = chat_history_context

    @property
    def memory_context(self) -> str:
        return self._memory_context

    @property
    def chat_history_context(self) -> str:
        return self._chat_history_context
