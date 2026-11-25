依据用户修改要求调整指定剧本方案，只输出符合 ScriptResult 的 JSON。

项目要求：
{request}

本次修改要求、原剧本与相邻剧情：
{content}

仅返回 candidates 中一个方案，episodes 中仅含 current_episode 对应的一集。
保持候选 id、title、rationale 和分集 number 完全一致。按照 feedback 修改正文、梗概、开场和结尾；未要求调整的设定保持一致。
遵守项目目标时长与声音形式，保持相邻集人物、动作和伏笔的连续性。用户要求优先于一般创作建议。
不要复制原文充当修改结果；把修改落实到具体对白、动作和节奏中。不增加其他方案，不输出说明或 Markdown。
