# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

"""将审稿意见确定性地关联到镜头和修改范围，供模型修复与逐项复查。

Deterministically associate review comments with shots and edit scopes for model repairs and
item-by-item rechecks.
"""
import hashlib
import json
import re


class QualityDirectionOperations:
    @staticmethod
    def quality_direction_instruction(direction):
        contract = (
            "修改权限优先于具体建议：只修改 editable_shot_ids，其他镜头和现有旁白、"
            "声音计划、时长全部固定。建议要求新增台词、重写已生成镜头或改变既有事实时，"
            "用可修改镜头的动作、构图和反应表达同一结果，不执行冲突要求。"
            "cut 只改变剪辑关系，不能抹去前镜已经发生的动作或道具变化；"
            "同一事件后镜不得恢复前镜变化前的状态，除非已确认剧本明确有时间转换。\n"
        )
        contract += (
            "保留完整 narration 和唯一 narrator speech_plan，不拆声音计划或改 delivery。"
            "在 speech_beats 中按原文和标点编排句段时间，配合 visual 的对应动作节拍，"
            "不得扩大已有配音有声时间窗；优先调整 visual 切镜和动作时刻匹配现有配音，"
            "允许旁白结束后保留静默反应或环境声，不能要求新增台词。"
            "句间时间仅为估算，不声称逐词实测。以下具体建议服从上述硬约束，"
            "旧建议若要求拆 speech_plan 或延长声音窗口，改用等效画面节拍落实。\n"
            if direction.get("speech_sync") else "")
        return contract + "具体修改要求：" + "；".join(direction["requested_fixes"])

    @staticmethod
    def quality_issue_shot_ids(episode, issue, eligible_ids=None):
        eligible_ids = set(eligible_ids) if eligible_ids is not None else {s.id for s in episode.shots}
        location = issue.get("location", "")
        prefix = r"(?:shot[_\s]*|镜头\s*|镜\s*)"
        orders = {int(value) for value in re.findall(prefix + r"(\d+)", location, flags=re.IGNORECASE)}
        for start, end in re.findall(
                prefix + r"(\d+)\s*(?:[–—~～-]|至)\s*(?:" + prefix + r")?(\d+)",
                location, flags=re.IGNORECASE):
            lower, upper = sorted((int(start), int(end)))
            orders.update(s.order for s in episode.shots if lower <= s.order <= upper)
        matched = {s.id for s in episode.shots if s.order in orders or re.search(
            r"(?<![\w])" + re.escape(s.id) + r"(?![\w])", location)}
        # Unknown locations retain the full scope. A known frozen shot does not
        # make every editable shot responsible for an isolated issue in that shot.
        return matched & eligible_ids if matched else eligible_ids

    def build_quality_directions(self, episode, issues, eligible_ids):
        eligible_ids = set(eligible_ids)
        directions = []
        seen = {}
        for issue in issues:
            targets = self.quality_issue_shot_ids(episode, issue)
            fixes = issue.get("requested_fixes") or [issue.get("fix", "修复当前明确的技术冲突")]
            evidences = issue.get("evidences") or [issue.get("evidence", "")]
            instruction = "；".join(fixes)
            speech_sync = issue.get("category") == "timing" and re.search(
                r"speech_plan|delivery|旁白|逐句|逐段|台词", instruction + issue.get("evidence", ""))
            speech_sync = speech_sync and not any(
                line.source == "native" for shot in episode.shots if shot.id in targets
                for line in (shot.speech_plan or []))
            goal = re.sub(r"\s+", "", instruction)
            if speech_sync:
                goal = "voiceover_visual_sync"
            elif issue.get("category") == "continuity":
                # One boundary repair can carry several complementary suggestions.
                goal = "continuity"
            identity = {"category": issue.get("category", ""), "shots": sorted(targets), "goal": goal}
            key = "direction_" + hashlib.sha256(
                json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:20]
            if key in seen:
                existing = seen[key]
                existing["requested_fixes"] = list(dict.fromkeys(existing["requested_fixes"] + fixes))
                existing["evidences"] = list(dict.fromkeys(existing["evidences"] + evidences))
                existing["evidence"] = "；".join(filter(None, existing["evidences"]))
                existing["instruction"] = self.quality_direction_instruction(existing)
                feedback = issue.get("direction_feedback", "")
                if feedback and feedback not in seen[key]["feedback"]:
                    seen[key]["feedback"] = "；".join(filter(None, [seen[key]["feedback"], feedback]))
                continue
            neighbors = set(targets)
            for index, shot in enumerate(episode.shots):
                if shot.id in targets:
                    neighbors.update(s.id for s in episode.shots[max(0, index - 1):index + 2])
            editable = targets & eligible_ids
            if issue.get("category") == "continuity" or not editable:
                editable = neighbors & eligible_ids
            # Any edit to an endpoint can affect a continuing neighbor, even when
            # the review labels the original issue as timing or execution.
            while True:
                previous_editable = editable.copy()
                for previous, shot in zip(episode.shots, episode.shots[1:], strict=False):
                    if shot.continuity == "continue" and {previous.id, shot.id} & editable:
                        neighbors.update((previous.id, shot.id))
                        editable.update({previous.id, shot.id} & eligible_ids)
                if editable == previous_editable:
                    break
            directions.append({
                "direction_id": key, "category": issue.get("category", "execution"),
                "location": issue.get("location", ""), "evidence": issue.get("evidence", ""),
                "instruction": instruction,
                "requested_fixes": list(dict.fromkeys(fixes)), "evidences": list(dict.fromkeys(evidences)),
                "speech_sync": bool(speech_sync),
                "target_shot_ids": [s.id for s in episode.shots if s.id in targets],
                "context_shot_ids": [s.id for s in episode.shots if s.id in neighbors],
                "editable_shot_ids": [s.id for s in episode.shots if s.id in editable],
                "feedback": issue.get("direction_feedback", ""), "applied_changes": {},
            })
            seen[key] = directions[-1]
            directions[-1]["instruction"] = self.quality_direction_instruction(directions[-1])
        return directions

    def normalize_quality_directions(self, episode, directions, eligible_ids):
        issues = [{**d, "fix": d.get("instruction", ""), "direction_feedback": d.get("feedback", "")}
                  for d in directions if self.quality_issue_shot_ids(episode, d, eligible_ids)]
        normalized = self.build_quality_directions(episode, issues, eligible_ids)
        for direction in normalized:
            # 根因一致的旧方向只保留一次，已应用的修改仍提供给独立复查。
            # Deduplicate old directions with the same root cause; still supply applied changes to independent
            # rechecks.
            for old in directions:
                single = self.build_quality_directions(episode, [
                    {**old, "fix": old.get("instruction", "")}], eligible_ids)[0]
                if single["direction_id"] == direction["direction_id"]:
                    direction["applied_changes"].update(old.get("applied_changes", {}))
        return normalized

    @staticmethod
    def quality_direction_results(review, directions):
        """独立审稿逐项确认；遗漏、重复检查或没有实际修改都不算解决。

        Independent reviews confirm every item; omissions, duplicate checks or no actual edits do not
        count as resolution.
        """
        checks = {}
        for check in review.direction_checks:
            checks.setdefault(check.direction_id, []).append(check)
        results, unresolved = [], []
        for direction in directions:
            matches = checks.get(direction["direction_id"], [])
            check = matches[0] if len(matches) == 1 else None
            resolved = bool(check and check.status == "resolved" and direction.get("applied_changes"))
            reason = (check.evidence if check else "该优化方向缺少唯一的逐项复查结果")
            if check and not direction.get("applied_changes"):
                reason = "该方向对应镜头尚未应用有效字段修改；" + reason
            results.append({"direction_id": direction["direction_id"],
                            "status": "resolved" if resolved else "unresolved", "evidence": reason})
            if not resolved:
                unresolved.append({
                    "direction_id": direction["direction_id"], "severity": "major",
                    "category": direction["category"], "location": direction["location"],
                    "evidence": direction["evidence"], "fix": direction["instruction"],
                    "requested_fixes": direction.get("requested_fixes", [direction["instruction"]]),
                    "evidences": direction.get("evidences", [direction["evidence"]]),
                    "direction_feedback": reason + ("；复查建议：" + check.fix if check and check.fix else ""),
                })
        return results, unresolved
