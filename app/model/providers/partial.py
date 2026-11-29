# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""Extract complete storyboard objects from a truncated response, without filling fields."""
import json
import re

from app.domain import ShotPlan
from app.model.providers.recovery import unique_object


def storyboard_prefix(output, start, count, duration):
    # Only the explicit storyboard root is eligible. Other contracts stay all-or-nothing.
    content = output.strip()
    if content.startswith("```") and "\n" in content:
        content = content.split("\n", 1)[1]
    root = re.match(r'\s*\{\s*"shots"\s*:\s*\[', content)
    if not root:
        return None
    decoder = json.JSONDecoder(object_pairs_hook=unique_object)
    position, values = root.end(), []
    required = {"id", "order", "duration", "beat", "visual", "camera", "start_state",
                "end_state", "continuity", "narration", "speech_plan", "sound", "asset_ids"}
    try:
        while len(values) < count:
            while position < len(content) and content[position].isspace():
                position += 1
            if position == len(content) or content[position] == "]":
                break
            try:
                value, end = decoder.raw_decode(content, position)
            except json.JSONDecodeError:
                # The incomplete final object stays in the original archive, never in the plan.
                break
            if not isinstance(value, dict) or not required <= value.keys():
                return None
            if value["order"] != start + len(values) or value["duration"] != duration:
                return None
            values.append(value)
            position = end
            while position < len(content) and content[position].isspace():
                position += 1
            if position == len(content) or content[position] == "]":
                break
            if content[position] != ",":
                return None
            position += 1
        if not values:
            return None
        plan = ShotPlan.model_validate({"shots": values})
        if len({shot.id for shot in plan.shots}) != len(plan.shots):
            return None
        if any(shot.speech_plan is None or not shot.start_state or not shot.end_state for shot in plan.shots):
            return None
        return plan
    except (ValueError, RecursionError):
        return None
