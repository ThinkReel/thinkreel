# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Conservative corrections for newly generated character specifications."""
import re


NECK_TOOL = re.compile(
    r"(?:脖子|脖颈|颈部|脖)(?:上|处)?(?:固定)?(?:挂着?|悬挂着?|佩戴着?)"
    r"(?:了|一把|一个|个|一柄|把|柄|枚|根|的|旧|老|小|大|铁|金属|\s){0,8}"
    r"(?P<tool>扳手|钳子|锤子)"
)


def negated(text, match):
    prefix = text[max(0, match.start() - 12):match.start()]
    return bool(re.search(r"(?:不|禁止|避免|不能|不得|不要)[^，。；;]{0,10}$", prefix))


def normalize_generated_asset(asset, brief):
    """Do not rewrite user input, existing assets, or intentionally unusual props."""
    if asset.kind != "character":
        return asset
    intent = brief.source + "\n" + brief.requirements
    # An explicit original requirement wins over everyday realism.
    if any(not negated(intent, match) for match in NECK_TOOL.finditer(intent)):
        return asset
    corrections = []
    for field in ("visual_prompt", "invariants"):
        original = getattr(asset, field)

        def replace(match, original=original, field=field):
            if negated(original, match):
                return match[0]
            corrected = match["tool"] + "收在腰侧工具袋内"
            corrections.append({"field": field, "original": match[0], "replacement": corrected,
                                "reason": "硬工具不作为颈部装饰，保留职业道具并纠正位置"})
            return corrected

        setattr(asset, field, NECK_TOOL.sub(replace, original))
    if corrections:
        asset.preparation["natural_props"] = corrections
    return asset
