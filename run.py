# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""保持原工程 python run.py 启动方式。

Preserve the original python run.py startup command.
"""
import asyncio
import os
from pathlib import Path
import uvicorn
from dotenv import load_dotenv


async def serve(config):
    try:
        await uvicorn.Server(config).serve()
    except SystemExit as exc:
        # 将启动失败转为返回值，避免调试器事件循环提前抛出 BaseException。
        # Convert startup errors to return values so debugger event loops do not raise BaseException
        # prematurely.
        return exc.code
    return 0


def main():
    load_dotenv(Path(__file__).resolve().parent / ".env")
    config = uvicorn.Config("app.server.bootstrap:create_app", host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", os.getenv("AGENT_SERVER_PORT", "8000"))),
        workers=1, factory=True, loop="asyncio")
    # PyCharm 会将 asyncio.run 替换成不接受 loop_factory 的函数。
    # PyCharm replaces asyncio.run with a function that does not accept loop_factory.
    # Runner 管理独立事件循环，直接执行 serve，兼容 Python 3.12/3.13。
    # Runner manages an independent event loop and runs serve directly, supporting Python 3.12/3.13.
    try:
        with asyncio.Runner() as runner:
            exit_code = runner.run(serve(config))
    except KeyboardInterrupt:
        return
    if exit_code:
        raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
