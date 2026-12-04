# 参与贡献

欢迎报告问题、完善文档和提交功能改进。报告问题请说明复现步骤、运行模式、系统和版本，并清除日志里的凭证与个人资料。较大的功能先在 Issue 中讨论。

## 开发

```bash
bash bin/install.sh --extra dev
bash bin/frontend.sh build
bash bin/run.sh
```

Python 3.12–3.13、Node.js 22、uv 与具备 libass/CJK 字体的 FFmpeg；完整配置见 [部署指南](docs/deployment.md)。前端热更新运行 `bash bin/frontend.sh dev`，后端仍运行于 8000 端口。

按改动范围选择检查，保留第三方版权头和来源：

```bash
.venv/bin/ruff check app scripts
npm --prefix frontend run check
bash bin/source_notices.sh
```

每个自有源码文件使用两行 SPDX 许可证与版权署名，声明覆盖整个文件。作者姓名与联系方式
集中在 [AUTHORS.md](AUTHORS.md)，源码中保留 `ThinkReel` 署名。新增文件运行
`bash bin/source_notices.sh --write` 后再检查；JSON、提示词、SQL 基线及上游文件使用
同名 `.license` 旁置文件，保留原内容、数据库校验值与第三方声明。维护者默认署名为
Git 配置的 `ThinkReel <thinkreel@163.com>`；外部贡献须保留自己的署名及实际权属信息，
先与维护者确认新增或调整声明，不能冒用维护者署名。

[脚本说明](scripts/README.md) 列出本地集成回归。部分 `verify*` 工具及临时预览只在维护者本地保留，不属于公开仓库必需步骤。避免在测试中调用付费模型。

## 注释格式

自有源码、脚本和配置中的解释性注释使用中文在前、英文在后的双语格式。短注释写成相邻两行，
较长说明和文档字符串按语言分段；两种语言表达相同约束，保持缩进一致，并在自然语义处换行。
行尾说明较长时移到对应代码或配置项上方，示例代码只保留一份。

SPDX 与版权头保持原有简洁格式；shebang、编码声明、类型检查和格式化指令按工具规定原样保留。
第三方原文件及已纳管的 SQL 基线、迁移文件不为翻译而改写；补充说明放在旁置文档中，
避免改变上游内容或迁移校验和。提示词、接口文案与其他运行时字符串不属于注释。

SQL 说明见 [SQL 注释对照](docs/sql-comments.md)，第三方代码见 [上游代码说明](docs/upstream-comments.md)。

```python
# 先校验所有变更，避免保存部分状态。
# Validate all changes before saving to avoid partial state.
validate_changes(changes)
```

## 贡献许可

公开版本采用 AGPL-3.0-only。为保留项目的独立商业授权能力，代码和文档贡献合并前须明确接受 CLA；条款解读见 [CLA 中文说明](CLA.zh.md)，英文协议正文为准。你保留版权；协议授予包括专有商业授权在内的再许可权。仅签署 DCO 不替代 CLA。

在 PR 中填写模板并明确接受，标注第三方材料与授权情况。维护者保存接受记录及协议版本；未接受 CLA 的贡献暂不合并。提交问题和一般讨论无需 CLA。
