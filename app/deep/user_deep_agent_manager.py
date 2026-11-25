# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""按会话和模型隔离 Agent；检查点由服务生命周期统一管理。

Isolate Agents by session and model; manage checkpoints through the service lifecycle.
"""
from collections import OrderedDict


class UserDeepAgentManager:
    def __init__(self, maxsize=32):
        self.agents = OrderedDict()
        self.maxsize = maxsize

    async def get_or_create(self, key, factory):
        if key not in self.agents:
            self.agents[key] = factory()
        self.agents.move_to_end(key)
        if len(self.agents) > self.maxsize:
            _, agent = self.agents.popitem(last=False)
            await agent.close()
        return self.agents[key]

    async def close(self):
        for agent in self.agents.values():
            await agent.close()
        self.agents.clear()
