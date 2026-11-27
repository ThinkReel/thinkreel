# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""HTTP 参数采用大驼峰；内部 Python 保持 snake_case，兼容旧客户端输入。

HTTP parameters use PascalCase, internal Python uses snake_case; accept legacy client inputs.
"""
from pydantic import ConfigDict
from pydantic.alias_generators import to_pascal

from app.domain import Schema


class ApiRequest(Schema):
    model_config = ConfigDict(extra="forbid", alias_generator=to_pascal, populate_by_name=True)

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs):
        super().__pydantic_init_subclass__(**kwargs)
        for name, field in cls.model_fields.items():
            if not field.description:
                field.description = DESCRIPTIONS.get(name, f"{to_pascal(name)}：{name} 参数")
        cls.model_rebuild(force=True)


DESCRIPTIONS = {
    "title": "项目名称，1–120 字符", "source": "创作原文或内容需求，最多 50 万字符",
    "requirements": "受众、平台、目的、禁忌及交付要求", "style": "统一视觉风格及色彩光线约束",
    "episodes": "分集数量，1–100", "episode_seconds": "每集目标秒数，须为镜头秒数的整数倍",
    "shot_seconds": "单镜头秒数，4–15，须符合所选模型能力", "ratio": "成片画幅比例",
    "resolution": "目标分辨率，须符合视频模型能力", "variants_per_asset": "每项素材需要的参考变体数",
    "budget_cny": "历史兼容字段（已弃用），不限制制作费用", "model_overrides": "按 text/image/video/speech 指定模型目录 ID",
    "voiceover": "是否生成后期配音，不能与 NativeAudio 同时开启",
    "voice_id": "语音供应商声线 ID", "native_audio": "是否保留模型原生人声，与后期配音互斥",
    "delivery": "交付配置 JSON：subtitles=zh/en/bilingual/none；可修改后重新导出，保留视频片段",
    "stage": "制作阶段；auto 在剧本、参考素材及分镜确认点暂停",
    "reexport": "仅用于 edit；true 复用原片段与有效配音重新合成，成功后替换已有成片",
    "episode_numbers": "要处理的分集编号；空数组表示全量，剧本与素材阶段不能限定分集",
    "approved": "是否确认当前剧本素材或分镜", "feedback": "修改意见，最多 4000 字符",
    "candidate_id": "待选剧本候选 ID", "task_id": "供应商已创建的视频任务 ID，用于避免重复付费提交",
    "episode_number": "恢复任务所属分集编号", "shot_id": "恢复任务所属镜头 ID",
    "operation": "subtitles / extract_audio / normalize_audio / mix_audio",
    "input_file": "素材目录内已上传或生成的文件名", "audio_file": "混音时使用的已上传音频文件名",
    "cues": "字幕时间轴，每项 Start/End 为秒，Text 为字幕正文",
    "burn": "是否把字幕烧录到视频画面", "volume": "混入音轨的线性音量，0–2",
    "allow_paid_retry": "是否明确允许重新提交可能计费的供应商请求，默认 false",
    "url": "供应商可访问的 HTTPS 图片地址", "narration": "镜头旁白；保守估算语速与停顿风险，配音后实测时长",
    "message": "用户创作消息或修改需求", "request_id": "本会话幂等请求 ID；重放必须使用相同内容",
    "model": "文本模型目录 ID，auto 使用配置路由", "skill": "可选制作技能 ID",
    "attachments": "已上传文件的 Filename 列表，最多 20 个", "name": "会话名称",
    "action": "continue / script / asset / assets_confirm / asset_import / storyboard", "target_id": "候选或素材 ID；分镜确认为分集编号",
    "visual_prompt": "素材实际图片提示描述，最多 8000 字符", "invariants": "素材视觉锚点，最多 4000 字符",
    "reference_url": "导入参考图片的公共 HTTPS 地址",
    "content": "需保存的策划、质检或发布复盘正文", "kind": "笔记类型，用于检索及版本追踪",
    "id": "唯一标识；导入已有方案时应保持稳定",
    "number": "分集编号，从 1 连续编号", "synopsis": "本集梗概，保持人物因果和时间线",
    "script": "可供分镜展开的场次剧本", "hook": "开场钩子，须在成片中兑现",
    "cliffhanger": "非末集结尾悬念，末集可为空", "rationale": "候选方案的创作方向与理由",
    "order": "镜头顺序，从 1 连续编号", "duration": "镜头秒数，须符合项目 ShotSeconds",
    "beat": "该镜头承载的叙事节拍", "visual": "主体、起始状态、主要动作和结束状态",
    "camera": "景别、机位和主要运镜", "sound": "环境声、对白或配乐意图",
    "asset_ids": "引用的已确认素材 ID 列表，首项适合首帧",
    "asset_variants": "素材 ID 到已有变体索引的映射，索引从零开始",
    "video_prompt": "镜头视频提示词；导入分镜时由服务清空重建",
    "request": "模型执行请求；导入分镜时由服务清空", "remote": "远程任务断点；导入分镜时清空",
    "clip": "视频文件引用；导入分镜时清空", "voice": "语音文件引用；导入分镜时清空",
    "narration_timing": "旁白时长估算、局部修订记录与配音实测；导入分镜时由服务重算",
    "start": "字幕开始秒数，不能为负", "end": "字幕结束秒数，须晚于 Start",
    "text": "字幕正文，最多 2000 字符",
    "speech_plan": "已确认逐句声音计划；无台词用 []，历史未登记为 null",
    "speaker": "说话人物素材 ID，旁白为 narrator",
    "dialogue_check": "原声对白与时间轴核对结果；导入分镜时清空",
    "review_note": "人工试听依据；不可直接用剧本文字代替原声",
}
