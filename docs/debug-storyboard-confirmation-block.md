# 分镜确认仍然阻塞 [OPEN]

用户：修复后仍在真实项目点击确认第 1 集分镜报通用错误。
目标：让当前页面提供正确恢复入口，并验证完整点击链路。
会话：storyboard-confirmation-block。

| 假设 | 可能性 | 核验信号 |
| --- | --- | --- |
| A 校验字段未进入会话接口或前端状态 | 高 | 实际响应含字段而页面状态缺失，或响应缺失字段 |
| B 轮询刷新覆盖首次校验结果 | 高 | 加载或刷新后字段改变 |
| C 前端白名单吞掉新错误提示 | 高 | 后端返回明确提示而 userError 返回通用错误 |

现有证据：22:31:27–22:31:47 多次确认 400；栈包含新版本 speech_plan_service.py:187。
运行服务：PyCharm 启动 run.py，PID 28503，127.0.0.1:8000，22:30:35 启动。
阶段：收集运行时证据；尚未修改业务逻辑。

## 修复前证据

data/debug/trae-debug-log-storyboard-confirmation-block.ndjson：
- A：现场会话 HTTP 200，backendStatus=blocked、clientStatus=blocked；字段未被丢弃。
- C：speechMismatch=true、allowed=false、explicitErrorRetained=false；错误提示被前端白名单吞掉。
- B：截图仍有普通确认入口，当前源码遇 blocked 会禁用确认并显示调整入口；需要真实页面重新加载验证。

修复：前端白名单加入后端固定声音冲突提示；重新构建实际静态资源，无须重启后台。
下一步：验证实际应用页面与 API 链路，而非仅渲染分镜组件。

## 现场恢复与修复后证据

- 真实任务 69b7dda561864ba7b1a581581e13ebcc 首轮已改 narration/speech_plan，但仍保留说话与口型画面；校验继续阻断。
- 修复服务：增加一轮逐镜技术反馈，保留完整硬约束，首次返回从缓存复用。
- 第二轮模型返回已解决多数冲突，10、12 镜仍残留说话/口型描述。复用已返回分镜，人工将两镜改为停顿、目光、群臣礼仪；同步精简四镜旁白。
- 22:44:22 全部12镜通过结构、声音和镜内时长估算；使用现有 replace_storyboard 原子替换。素材11份及项目声音模式保持，分镜等待用户重新审阅确认。
- 浏览器实际 http://127.0.0.1:8000 项目页面：12/12 已保存，11/11 已确认，确认第1集分镜按钮 enabled。
- data/debug/repaired-confirmation.log：当前修复后的现场项目隔离副本，确认接口 HTTP200，下一阶段 prompts；不调用模型。
- 前端29项检查、构建、原项目恢复集成验证、分镜预览、声音门禁验证、ruff 均通过。
- data/debug/trae-debug-log-storyboard-confirmation-block.ndjson：pre-fix explicitErrorRetained=false；post-fix true，liveReadiness=passed，isolatedConfirmationStatus=200。

状态：[OPEN]，实际项目已恢复，等待用户审阅确认结果后清理临时插桩与调试记录。
当前服务无须重启即可读取修复后的项目与最新前端资源；新增后台自动第二轮修正会在下次服务启动加载。
