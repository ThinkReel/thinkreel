只纠正已收到分镜的结构与时间轴，返回完整 ShotPlan JSON。
原任务：{task}
本次镜头标识、顺序和时长约束：{layout}
校验问题：{issues}
原响应：{content}
所有时间均为当前镜头内部秒数，每镜从 0 重新计时，禁止使用整集累计秒数。
例如第 4 镜时长 10 秒，整集 36–38 秒应换算为镜内 6–8 秒。
同时检查 narration_start、speech_plan、speech_beats、subtitle_cues，不能混用两套时间。
保留原有全部台词、字幕原文、说话人、声音来源、素材绑定、画面与剧情证据；
不新增镜头、不删掉冲突字幕、不把字幕读成旁白，不通过清空台词绕过校验。
后期配音单条台词 start=narration_start、end=duration；原生对白按原文保留真实窗口。
无台词镜头 narration_start=0、speech_plan=[]。字幕须镜内有序、不重叠。
不得填入或改变制作产物、已提交请求、已实测音频时间轴。
