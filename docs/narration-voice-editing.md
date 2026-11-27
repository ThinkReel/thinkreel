# 在原项目修改旁白声音

已有视频修改配音属于后期制作。保留项目、旁白文字、素材和视频片段；新配音合成成功前，旧成片仍可预览、下载，并标记为等待重新合成。

可以直接在原对话中输入：

> 把第 1 集旁白换成低沉一点的男声，语速慢一点，保留原画面和台词，重新配音并合成。

Agent 先查询实际配置的音色及调节能力，再保存声音配置、提交 `edit` 任务。仅修改声音不能创建项目、重写剧本或切换项目。“新版本里按低沉沙哑男声做”仍按后期配音修改处理。

声音配置应用于整个项目的后期旁白。只有声音输入改变或明确要求重新生成时才清除旧配音；字幕和各集导出需要重新合成。视频、原生对白和其他项目保持原状态。结果未知的配音提交必须先核实，不能通过改设置绕过。

## 调节能力

| 模型协议 | 语速、音调、音量 | 风格指令 |
| --- | --- | --- |
| MiniMax | 支持 | 不支持 |
| CosyVoice | 支持 | 支持，须在当前配置中可用 |
| Qwen3-TTS Flash | 不支持覆盖 | 不支持 |

只能使用已配置的音色编号。降调和减慢语速可以近似低沉效果，但不能保证沙哑质感或特定演员的声音，需要试听。修改旁白声音不能替换视频模型生成的原生对白。

## HTTP 示例

将 `PROJECT_ID` 设为原项目 ID。若服务启用 API 认证，额外提供对应认证请求头。

```bash
curl -X POST "http://127.0.0.1:8000/api/projects/$PROJECT_ID/narration/voices"

curl -X POST "http://127.0.0.1:8000/api/projects/$PROJECT_ID/narration/voice" \
  -H 'Content-Type: application/json' \
  -d '{"pitch":-3,"speed":0.9,"regenerate":true}'

curl -X POST "http://127.0.0.1:8000/api/projects/$PROJECT_ID/jobs" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: narration-edit-001' \
  -d '{"stage":"edit","episode_numbers":[1],"reexport":true}'
```

`pitch` 单位为半音，`speed=1` 为正常语速，`vol` 为线性音量。保存配置不表示配音或导出已经完成；提交任务后以实际任务和成片状态为准。不同任务使用不同幂等键。

## 验证与加载

```bash
.venv/bin/python -m scripts.verify_narration_voice_edit
.venv/bin/python -m scripts.verify_postproduction_narration
.venv/bin/python -m scripts.verify_project_switch
```

验证使用隔离数据库、离线对话模型及模拟供应商请求，不调用付费模型。覆盖对话误建恢复、声音配置落库、供应商请求参数、HTTP 与聊天音色更新、旧成片保留、未知提交保护和断线重放。

已经运行的服务需要重新启动才能加载新增工具和路由；仅刷新浏览器不会更新服务端代码。

## 会话项目列表与切回

制作面板顶部的「会话项目」列出这个对话保留的项目。同名项目通过短 ID 区分。
选择历史项目后，素材、分镜、配音和成片显示该项目当前状态，后续修改与制作作用于所选项目。
也可直接说「查看这个会话的项目，切回原来的《三日凌空》继续修改」；
Agent 使用 `list_session_projects` 和 `switch_session_project`，不重新创建项目。
正在回复时需等待回答完成再从界面切换；后台制作任务继续执行，切回后可查看结果。

历史会话从保存的项目快照和创建工具记录补齐列表，仅恢复有会话关联证据且仍存在的项目。
会话项目关联使用 SQL `1.4.0` 增量表持久化，切换与新建都会保留旧关联。
列表不会显示其他会话的项目。

```bash
curl -X POST "http://127.0.0.1:8000/api/sessions/$SESSION_ID/projects"
curl -X POST "http://127.0.0.1:8000/api/sessions/$SESSION_ID/projects/switch" \
  -H 'Content-Type: application/json' -d '{"ProjectId":"原项目ID"}'
```

## 配音默认保留原背景音

后期旁白与原镜头音轨混合，旁白期间原音降至 35%，旁白前后保留原音量。
使用生成的原始镜头音轨，避免把已配音的旧成片再次叠加。没有原音轨的镜头只输出配音。
原声对白接旁白的互斥规则保持不变；明确选择静音的镜头仍输出静音。
原音是混合轨，若其中已有对白也会保留；当前不提供只分离背景音乐的能力。

仅修改声线、语速或旁白文本不会关闭原音。用户明确要求关闭原背景音时设置
`preserve_original_audio=false`，恢复设为 `true`，再提交 `edit` 重新合成。
这个设置落库到项目组件；仅改变混音不会清除或重新生成已有配音。

```bash
curl -X POST "http://127.0.0.1:8000/api/projects/$PROJECT_ID/narration/voice" \
  -H 'Content-Type: application/json' -d '{"preserve_original_audio":true}'
.venv/bin/python -m scripts.verify_session_projects
.venv/bin/python -m scripts.verify_audio_export
```

本地恢复工具 `scripts.restore_original_soundtrack` 复用原镜头、已有配音和已导出的字幕，
不调用模型；先检查，再用 `--apply` 备份并合成。合成期间项目修订改变时不覆盖当前成片。
