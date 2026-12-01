# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""图片明确拒绝后的有限自动适配；未知请求不重提，成功素材不重做。

Bounded automatic adaptation after explicit image rejection; never resubmit unknown requests or
recreate successful assets.
"""
import asyncio
import json

from pydantic import Field

from app.domain.values import Schema
from app.model.providers.image_error import confirmed_image_rejection
from app.prompt import production as prompts
from app.server.service.async_io import run_io
from app.utils.public_errors import public_error


class ImagePromptRepair(Schema):
    prompt: str = Field(min_length=1, max_length=6000)


class ImageRecoveryOperations:
    async def image_with_recovery(self, project, job, asset, record, prompt, purpose, *,
                                  references=None, state_lock=None, repair_model_code=None):
        lock = state_lock if state_lock is not None else asyncio.Lock()
        while True:
            async with lock:
                # URL 已保存即表示返回已收到，只需恢复下载；不重复提交模型。
                # A saved URL means the response was received; recover downloads without resubmitting the model
                # request.
                if record.get("status") == "submitting" and record.get("url"):
                    record["status"] = "generated"
                    await run_io(self.save, project)
                elif record.get("status") == "submitting" and confirmed_image_rejection(record):
                    record["status"] = "failed"
                    record["error"]["kind"] = "content_rejected"
                    record["error"]["message"] = public_error("OutputImageSensitiveContentDetected")
                    await run_io(self.save, project)
                    await run_io(self.checkpoint, job, asset.name + "：已核实旧请求明确被拒绝，开始自动适配图片表达")
                recovery = record.get("auto_repair") or {}
                current_prompt = recovery.get("prompt") or record.get("prompt") or prompt
                if record.get("status") in {"failed", "adapting"} and confirmed_image_rejection(record):
                    completed_rounds = recovery.get("round", 0)
                    if completed_rounds >= 2:
                        raise ValueError("参考图片经两轮自动适配仍未通过内容检查；已完成素材保留，请调整该素材或导入参考图")
                    round_number = completed_rounds + 1
                    await run_io(self.checkpoint, job,
                                 f"{asset.name}：图片未通过内容检查，正在自动适配第 {round_number}/2 轮")
                    _, spec = self.settings.choose("image", project.brief)
                    content = {
                        "asset": asset.model_dump(include={"id", "kind", "name", "description",
                                                          "visual_prompt", "invariants", "feedback"}),
                        "current_prompt": current_prompt,
                        "rejection_code": record["error"]["code"],
                        "round": round_number, "max_prompt_chars": min(6000, spec.max_prompt_chars),
                    }
                    repair_task = prompts.render("production/image_repair.md", request=prompts.context(project),
                                                 content=json.dumps(content, ensure_ascii=False))
                    record["status"] = "adapting"
                    await run_io(self.save, project)
                    # 少数修复文本请求串行；共用项目锁，避免并发图片归档覆盖费用与文本缓存。
                    # Serialize the few repair text requests under the project lock to prevent concurrent image
                    # archiving from overwriting costs and text caches.
                    repair = await self.text(project, repair_task, ImagePromptRepair,
                                             {"prompt": current_prompt + "\n采用原创场景与服装，无商标、队徽或受保护图案。"},
                                             **({"model_code": repair_model_code} if repair_model_code else {}))
                    revised_prompt = repair.prompt.strip()
                    if not revised_prompt or len(revised_prompt) > spec.max_prompt_chars:
                        raise ValueError("图片自动适配提示词超出模型限制，请调整素材描述")
                    if revised_prompt == current_prompt.strip():
                        raise ValueError("参考图片自动适配未产生有效修改，请调整素材描述或导入参考图")
                    attempts = list(recovery.get("attempts", []))
                    attempts.append({"prompt": current_prompt, "error": dict(record["error"])})
                    record["auto_repair"] = {
                        "round": round_number, "prompt": revised_prompt, "attempts": attempts,
                        "original_prompt": recovery.get("original_prompt", current_prompt),
                    }
                    record["status"] = "repairing"
                    record.pop("error", None)
                    record["prompt"] = revised_prompt
                    await run_io(self.save, project)
                    current_prompt = revised_prompt
                await run_io(self.checkpoint, job, asset.name + "：生成或恢复参考图片")
            try:
                await self.image(project, record, current_prompt, purpose, references=references, state_lock=lock)
            except Exception:
                if record.get("status") == "failed" and confirmed_image_rejection(record):
                    continue
                raise
            if record.get("auto_repair"):
                async with lock:
                    await run_io(self.checkpoint, job, asset.name + "：自动适配完成，参考图片已保存，等待确认")
            return
