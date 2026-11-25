纠正当前剧本修订的输出范围，只返回符合 ScriptResult 的 JSON。

原始修改任务：
{task}

已收到的修订内容：
{content}

本轮范围错误：{error}
这是第 {attempt}/2 轮范围纠正。

仅返回指定候选的 current_episode，candidates 和 episodes 均只能包含一项，number 必须等于请求中的集号。
候选 id、title、rationale 完全复用原任务；它们由系统固定，不属于正文修改范围。
保留已按 feedback 落实的对白、动作、场景、梗概、开场和结尾改动，只纠正输出范围与必要的剧情衔接。
不添加新候选、其他分集或事实，不把相邻集内容合并进当前集，不输出解释或 Markdown。
