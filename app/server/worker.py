# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""生成任务与索引/归档独立调度；SQL 租约与付费恢复标记共同防止重复提交。

Schedule generation separately from indexing/archiving; SQL leases and paid-request recovery
markers jointly prevent duplicate submissions.
"""
import asyncio
import fcntl
import logging

from app.domain.errors import Pending
from app.server.service.async_io import run_io
from app.model.call_logging import diagnostic_context
from app.utils.public_errors import log_failure, public_error

logger = logging.getLogger(__name__)


class Worker:
    retry_interval = 1.0
    max_retry_interval = 30.0
    idle_interval = 0.5
    pending_interval = 10.0
    cancellation_interval = 0.5

    def __init__(self, service):
        self.service = service
        self.task = None
        self.background_tasks = []
        self.lock_file = None
        self.ready = False
        self.error = ""
        self.background_errors = {}
        self.slot_states = []
        self.active_projects = set()
        self.claim_lock = asyncio.Lock()

    def start(self):
        self.lock_file = (self.service.settings.data_dir / "worker.lock").open("a")
        try:
            fcntl.flock(self.lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except Exception as exc:
            self.lock_file.close()
            self.lock_file = None
            if isinstance(exc, BlockingIOError):
                raise RuntimeError(
                    f"数据目录 {self.service.settings.data_dir.resolve()} 已有 Worker 正在运行；"
                    "请停止已有实例，或设置 DATA_DIR 为独立目录。") from exc
            raise
        self.slot_states = [(False, "") for _ in range(self.service.settings.max_inflight_projects)]
        self.task = asyncio.create_task(self.run_slots())
        self.task.add_done_callback(self._task_done)
        for name, function, interval in (
                ("indexes", self.service.storage.flush_indexes, 1),
                ("media", self.service.media.registry.sync_pending, 60)):
            task = asyncio.create_task(self.background(name, function, interval))
            self.background_tasks.append(task)

    def _task_done(self, task):
        self.ready = False
        if not task.cancelled() and (exc := task.exception()):
            self.error = type(exc).__name__
            logger.error("Production worker stopped: %s", self.error)

    def healthy(self):
        return bool(self.ready and self.task and not self.task.done())

    def slot_status(self, slot, ready, error=""):
        self.slot_states[slot] = (ready, error)
        self.ready = all(state[0] for state in self.slot_states)
        self.error = next((state[1] for state in self.slot_states if state[1]), "")

    async def run_slots(self):
        tasks = [asyncio.create_task(self.loop(slot)) for slot in range(len(self.slot_states))]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _io(self, function, *args):
        return await run_io(function, *args)

    async def stop(self):
        self.ready = False
        tasks = [task for task in [self.task, *self.background_tasks] if task]
        try:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            self.background_tasks.clear()
            self.active_projects.clear()
            if self.lock_file:
                self.lock_file.close()
                self.lock_file = None

    async def background(self, name, function, interval):
        delay = interval
        while True:
            try:
                await self._io(function)
                self.background_errors.pop(name, None)
                delay = interval
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.background_errors[name] = type(exc).__name__
                logger.warning("%s worker retrying after %s", name, type(exc).__name__)
                delay = min(max(delay * 2, 1), 60)
            await asyncio.sleep(delay)

    async def execute(self, job):
        async def cancellation():
            while True:
                latest = await self._io(self.service.storage.get, "jobs", job["id"])
                if latest["cancel_requested"]:
                    raise InterruptedError("用户取消；已完成内容已保留")
                await asyncio.sleep(self.cancellation_interval)

        async def heartbeat():
            while True:
                await asyncio.sleep(10)
                if not await self._io(self.service.storage.renew_job, job["id"], job["lease_token"]):
                    raise InterruptedError("制作任务租约已失效")

        business = asyncio.create_task(self.service.execute(job))
        lease = asyncio.create_task(heartbeat())
        cancelled = asyncio.create_task(cancellation())
        try:
            done, _ = await asyncio.wait([business, lease, cancelled], return_when=asyncio.FIRST_COMPLETED)
            if cancelled in done:
                await cancelled
            if lease in done:
                # 丧失租约时停止新业务操作。正在落库/发送的请求仍由 submitting 状态保护。
                # Stop new business operations when the lease is lost; submitting state still protects requests
                # being saved or sent.
                await lease
            await business
        finally:
            business.cancel()
            lease.cancel()
            cancelled.cancel()
            await asyncio.gather(business, lease, cancelled, return_exceptions=True)

    async def loop(self, slot=0):
        retry_delay, active, result = self.retry_interval, None, None
        while True:
            try:
                if result is not None:
                    # 只重试最终状态保存，不重执行已完成业务。
                    # Retry only final-status persistence without rerunning completed business operations.
                    status, error = result
                    await self._io(self.service.storage.finish_job, active["id"], active["lease_token"],
                                   status, error, self.pending_interval)
                    self.active_projects.discard(active["project_id"])
                    active, result = None, None
                if active is None:
                    async with self.claim_lock:
                        active = await self._io(self.service.storage.claim_job, tuple(self.active_projects))
                        if active:
                            self.active_projects.add(active["project_id"])
                self.slot_status(slot, True)
                retry_delay = self.retry_interval
                if active is None:
                    await asyncio.sleep(self.idle_interval)
                    continue
                if active["cancel_requested"]:
                    result = ("cancelled", "")
                    continue
                try:
                    with diagnostic_context(job_id=active["id"], project_id=active["project_id"], stage=active["stage"]):
                        await self.execute(active)
                    result = ("succeeded", "")
                except Pending:
                    result = ("queued", "")
                except InterruptedError as exc:
                    result = ("cancelled", str(exc))
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    result = ("failed", public_error(exc))
                    log_failure(logger, exc, error_id=active["id"], job_id=active["id"],
                                project_id=active["project_id"], stage=active["stage"])
            except asyncio.CancelledError:
                # 同目录重新启动可显式释放自己的租约；远端请求状态不会被清除。
                # Restarting in the same directory can explicitly release its own lease without clearing remote
                # request states.
                if active:
                    try:
                        await self._io(self.service.storage.finish_job, active["id"], active["lease_token"],
                                       *(result or ("queued", "")), 0)
                    except Exception:
                        logger.warning("停机任务保留租约，过期后恢复")
                raise
            except Exception as exc:
                self.slot_status(slot, False, type(exc).__name__)
                logger.warning("Production worker retrying after %s", self.error)
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, self.max_retry_interval)
