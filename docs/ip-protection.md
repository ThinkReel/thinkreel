# 作者声明与侵权线索 / Attribution and infringement evidence

## 源码声明

自有源码采用两行简洁文件头：SPDX 许可证标识与 `Copyright (c) 2026 ThinkReel` 署名。
作者 `ThinkReel` 及邮箱 `thinkreel@163.com` 集中记录在 [AUTHORS.md](../AUTHORS.md)，沿用仓库 Git 配置。
这是公开署名约定，不能代替真实权属证明，
签商业订单时仍应使用有权授权的真实法律主体。外部作者的贡献及上游材料保留自己的权利。

Python、Shell、JS/JSX、CSS、HTML、YAML、TOML 和配置源码采用文件头。
声明适用于文件内全部代码，不在每一行后重复插入注释；逐行重复不能增强版权保护，
还可能损坏多行字符串、Shell 续行等语法。

```python
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel
```

JSON 不支持注释，提示词不应混入元数据，已执行 SQL 基线不能改变哈希；
这些文件使用同名旁置文件，例如 `examples/brief.json.license` 和
`sql/sqlite/1.0.0.sql.license`（具体文件名以目录为准）。原上游文件保持不变，
旁置文件注明 Apache-2.0 及原有版权信息。构建产物、依赖、锁文件和二进制不冒用作者署名；
前端构建从源码保留许可注释，Python 包携带原许可和旁置声明。

```bash
# 检查覆盖；新源码缺少声明时返回非零。
bash bin/source_notices.sh

# 对自有源码补齐声明；已有上游声明不覆盖。
bash bin/source_notices.sh --write

# 调整公开署名时同时更新 AUTHORS.md 与 CI 默认值，并核对实际权属。
SOURCE_AUTHOR='你的公开署名' SOURCE_COPYRIGHT_HOLDER='有权持有版权的主体' \
  bash bin/source_notices.sh --write --replace-identity
```

工具检查覆盖与一致性，不证明作者身份，也不是整个依赖树的法律审计。
当前统一署名只适用于这次纳入管理的自有源码；有新外部贡献时须先记录实际作者与授权，
相应扩展检查策略，不能用统一模板覆盖贡献者署名。
工具默认拒绝覆盖不同的已有署名；`--replace-identity` 仅用于明确核实权属后的维护操作。

## 能检测哪些情况

**商用不等于侵权。** AGPL 允许商用和收费；不能仅凭出售视频、收取订阅费或提供托管服务，
认定对方违反许可。应核查受覆盖作品分发时的许可和对应源码义务，修改版网络服务是否按
第 13 条向用户提供对应源码，以及对方是否取得适用的独立商业授权。

| 技术手段 | 能提供的线索 | 局限 |
| --- | --- | --- |
| 买家专属交付编号、HMAC 标识和私有台账 | 将取得的疑似源码包关联到已记录交付，校验台账完整性 | 标识可删除、可复制；匹配不能单独证明买家侵权 |
| 文件 SHA-256 与源码相似度 | 识别原样复制或部分复用 | 公共代码和上游依赖也会相同，不能据此唯一定位买家；相似度工具尚未实现 |
| 公开仓库、公开前端资源和销售页面监测 | 发现未保留声明的分发、销售线索与疑似复用 | 只能覆盖公开材料，私有部署和后端代码通常不可见；自动监测尚未实现 |
| 商业版本的签名许可文件或明确披露的授权服务 | 校验购买主体、版本、期限和授权范围，记录授权服务使用 | 可修改源码绕过，离线签名不能证明实际部署数量；授权校验和服务尚未实现 |
| 输出作品的显式或隐式水印 | 辅助辨认使用工具或交付来源 | 重编码、剪辑可破坏；识别出工具使用也不代表侵权；输出水印尚未实现 |

当前已实现的是**离线源码交付追溯与哈希台账**。没有自动商业使用探测、
运行数据回传、远程停机、授权服务器或对全网进行的持续监测。
开源客户端中不存在无法删除的商业使用探针；未知私有系统是否运行本项目，
无法仅靠客户端代码可靠获知。公开版本的合法使用不能被商业授权校验额外限制。

## 使用已有追溯工具

买家订单与接受记录准备好后，用 [商业交付工具](source-licensing.md) 打包。
遇到疑似转售包，先保留获取来源、页面、时间和原文件；不要执行其源码：

```bash
bash bin/deliver_source.sh trace /path/to/suspected-source.tar.gz
```

工具读取本地 `data/licensing/` 台账，输出命中的交付编号、内部买家编号、订单与标识位置。
未匹配不能排除代码被修改或标识被移除；多个买家共享的公开代码哈希不能用于唯一归责。
对拟公开发布的证据，先移除买家资料、内部订单信息和密钥。

建议流程：保留版本与权属记录 → 留存商业订单和接受记录 → 买家专属交付 →
监测公开渠道 → 固定取得的原始证据 → 离线比对 → 核查适用许可或合同 →
基于完整证据决定后续处理。软件著作权登记、版本存证和可信时间戳可作为补充材料，
但都不是技术上自动判定侵权的机制。

## English

Project-authored source uses two-line SPDX and copyright notices, retaining `Copyright (c) 2026 ThinkReel`.
The author identity and contact, `ThinkReel <thinkreel@163.com>`, are recorded in [AUTHORS.md](../AUTHORS.md).
This does not prove
legal ownership. Original upstream attribution is preserved. JSON, prompts, SQL baselines and upstream files
use adjacent `.license` files so their contents and checksums remain intact. Run `bash bin/source_notices.sh`
to check, or add `--write` to apply notices to project-authored files.

Commercial use alone is permitted by AGPL and is not evidence of infringement. Check applicable distribution
and Corresponding Source requirements, section 13 for modified network versions, or a separately agreed
commercial license.

The existing offline delivery tool can match recorded delivery tags and file hashes in a legitimately obtained
suspected archive. Tags can be removed or copied; matches are leads, not proof of liability. Public monitoring,
similarity analysis, signed commercial entitlements and output watermarking are possible additional measures,
but are not implemented here and cannot reliably discover all private deployments.

No hidden runtime beacon, telemetry or remote shutdown has been added. Preserve original evidence, attribution,
release records and accepted commercial agreements, and evaluate the license path before alleging a violation.
