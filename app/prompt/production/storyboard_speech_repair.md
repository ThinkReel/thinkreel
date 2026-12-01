调整现有分镜的声音计划，使其满足当前项目声音方案及可执行约束。
原任务（含声音模式、已确认剧本与素材）：{task}
现有分镜：{content}
校验反馈：{issues}

严格保留每镜 id、order、duration、asset_ids、asset_variants；不修改项目声音模式。
保留剧本剧情、人物意图、笑点铺垫和兑现，通过调整声音、动作及反应解决冲突。
后期旁白模式：使用单条 narrator/narration/voiceover 或人物/off_screen/voiceover，
保留已确认的说话身份、用户镜头音色设置；人物画外音不要求出镜或对口型。text=narration，
start=narration_start、end=duration。把人物对白的剧情信息转为简短旁白与可见动作，
不保留说话、唱歌、喊话、口型要求或带台词的引号；画面描述仅写动作和反应。
不让旁白替代可见的关键结果，每秒约3个字，留出动作及情绪停顿。
原生模式：逐句保留剧本原文、人物和先后顺序，按时间窗合理分配，
不新增或改写台词、不重叠、不越镜，每秒约3字并预留停顿。
全部可听台词进入 speech_plan，narration 按顺序汇总；静默用 [] 和空 narration。
audio_source=inherit；清空 video_prompt/request/remote/clip/voice 及检查结果。
同步调整 start_state/end_state 和相邻镜头衔接，不破坏连续动作。
只输出符合原结构的 ShotPlan JSON，镜头范围以本轮提供的分镜为准，不补齐其他镜头。
