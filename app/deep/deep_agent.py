# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""DeepAgent 运行包装：实际复用原 AgentFactory、技能和子代理装配。

DeepAgent runtime wrapper reusing the original AgentFactory, skills and subagent assembly.
"""
from app.deep.core.factory import AgentFactory


class DeepAgent:
    def __init__(self, config, *, model, checkpointer, backend):
        self.factory = AgentFactory(config, llm=model, checkpointer=checkpointer, backend=backend)
        self.graph, self.tool_call_buddy = self.factory._create_raw()

    async def astream(self, messages, config):
        async for event in self.graph.astream_events({"messages": messages}, config=config, version="v2"):
            yield event

    async def close(self):
        await self.factory.close()
