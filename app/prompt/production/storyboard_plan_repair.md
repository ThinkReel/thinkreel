修复本轮生成分镜的结构与跨镜衔接，只输出当前范围的完整 ShotPlan JSON。
原任务：{task}
当前分镜：{content}
校验问题：{issues}
范围外上一镜（仅供衔接，不可修改）：{previous}
已确认素材与可用变体：{assets}

逐对核对 continuity、前镜 end_state、后镜 start_state 和素材绑定。
同一主体、同一时空的连续动作才用 continue：start_state 必须逐字继承前镜 end_state，
asset_ids 集合也必须一致，起止状态不得为空。首镜只能用 cut。
更换场景、日期、主体或比喻层时使用 cut，保留剧本中的时间与空间连接依据。
不能为通过校验机械复制不符合画面的状态或删除必要素材；同步核对 visual、camera、beat、sound。
保持每镜为同一时空连续机位的一次拍摄，不新增镜内硬切、分屏或可读文字要求。
只修复校验涉及的问题，保留原剧情、证据、节奏和有效镜头。
镜头 id、order、duration、narration、narration_start、audio_source、speech_plan、speech_beats
以及 request、video_prompt、remote、clip、voice 等其他字段全部原样保留。
只允许调整 visual、camera、beat、sound、start_state、end_state、continuity、asset_ids、asset_variants。
素材与变体必须来自已确认列表，不能生成素材或引用未知 id。保留有效的原变体选择。
输出前逐对核对全部相邻镜头（包括范围外上一镜），在本次调用内修正冲突后只输出最终 JSON。
