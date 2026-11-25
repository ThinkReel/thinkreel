# 许可与商业授权 / Licensing and commercial terms

ThinkReel 的自有代码公开版本采用 **AGPL-3.0-only**。根目录 [LICENSE](../LICENSE) 是完整标准文本，版本固定为第 3 版，并非 “or later”。软件版权仍归相应权利人，公开源码不转移所有权。

ThinkReel's original code is publicly licensed under **AGPL-3.0-only**. [LICENSE](../LICENSE) contains the standard, unmodified text. Copyright remains with the respective owners.

## 为什么选择 AGPL / Why AGPL

AGPL 保留使用、修改和商业分发的自由，同时要求符合条件的衍生作品保留相同许可，并覆盖修改版通过网络向用户提供服务的情形。这为另行销售闭源集成许可、企业支持和定制服务留下空间。它不保证排他市场，也不禁止所有竞争服务。

AGPL permits use, modification and commercial distribution while requiring covered derivatives to preserve the license. Section 13 also addresses modified versions offered over a network. This supports a business built on alternative licenses, support and customization, without promising market exclusivity.

| 场景 / Scenario | 公开授权下的原则 / Public-license principle |
| --- | --- |
| 本地学习、自用 / Local learning and use | 允许；运行本身不要求公开全部私人项目。Allowed; running the program alone does not require publishing all private work. |
| 制作和销售视频 / Creating and selling videos | 普通视频输出不因由 ThinkReel 生成就自动适用 AGPL；模型与素材权利另行判断。Ordinary video output is not automatically AGPL-covered; model and asset rights remain separate. |
| 分发源码或修改版 / Distributing source or derivatives | 按 AGPL 保留声明、许可与相应源码义务。Retain notices and comply with AGPL licensing and source requirements. |
| 分发 wheel、镜像或前端构建产物 / Distributing binaries, images or frontend builds | 对受 AGPL 覆盖的产物依第 6 条提供完整对应源码，包括必要构建脚本；独立第三方材料按原许可处理。Supply Corresponding Source for covered works under section 6, including required build scripts; third-party terms remain applicable. |
| 运行修改版网络服务 / Operating a modified network service | 按第 13 条向远程交互用户显著提供免费获取该版本对应源码的机会。Prominently offer remote users no-charge access to that version's Corresponding Source under section 13. |
| 不愿承担适用的 AGPL 源码或同许可义务 / Avoiding applicable AGPL obligations | 须在使用前取得覆盖该场景的独立商业授权。Obtain a separate commercial license covering the intended use. |

这张表是说明，不替代完整许可证。独立程序是否构成衍生作品取决于实际集成方式；仅通过 API 交互不意味着所有外部系统都必须开源。

The table explains the policy; the full license controls. Whether an integration forms a derivative depends on its actual design. API interaction alone does not automatically bring every external system under AGPL.

## 独立商业授权 / Separate commercial licensing

[LICENSE.commercial.md](../LICENSE.commercial.md) 保留现有商业 EULA，只有有效书面订单或明确接受记录约定适用时才生效；不要求 AGPL 用户同时接受。闭源集成、私有修改版服务、不按 AGPL 分发的产品等需求，应与维护者约定主体、版本、范围、费用和第三方边界。

[LICENSE.commercial.md](../LICENSE.commercial.md) preserves the commercial EULA as an alternative that requires a valid order or explicit acceptance. AGPL users do not have to accept it. Agree on the entity, version, scope, fees and third-party terms before using this alternative.

通过 [GitHub Issue](https://github.com/ThinkReel/thinkreel/issues) 联系维护者提出商业授权需求，订单与主体资料通过双方约定的私密渠道交换。公开仓库未设置价格，也不以付款、下载或 Issue 本身自动授予商业许可。

Contact the maintainers through a [GitHub issue](https://github.com/ThinkReel/thinkreel/issues) to request commercial terms; exchange order details privately. Downloading, opening an issue or making a payment alone does not establish a commercial license.

AGPL 允许收费、转售及合法 fork，不得将商业 EULA 的禁转售条款叠加到 AGPL 用户身上。已合规取得的公开许可不会因之后改为闭源或停止发布而自动撤销。商业许可也不能替换你无权再许可的第三方代码、素材或依赖的条款。

AGPL permits charging, resale and compliant forks. Commercial no-resale terms cannot be imposed on AGPL users. A later closed-source release does not revoke compliant grants already made. Alternative licenses cannot override rights in third-party code, assets or dependencies that the licensor does not control.

## 权利链与贡献 / Ownership and contributions

商业再许可只适用于许可方拥有版权或已取得充分再许可授权的部分。发布前核实自有代码权属，保留 [第三方声明](../THIRD_PARTY_NOTICES.md)，并按实际分发内容核对依赖许可证；当前声明不是完整依赖审计。

Alternative licensing is available only where the licensor owns the rights or has sufficient relicensing permission. Verify ownership before publishing, preserve [third-party notices](../THIRD_PARTY_NOTICES.md), and check the dependencies actually distributed. The current notice file is not a complete dependency audit.

外部贡献默认进入公开 AGPL 版本；为保留商业再许可能力，合并前须取得贡献者对 [CLA](../CLA.md) 的明确接受记录。未接受 CLA 的代码贡献暂不合并，不能仅靠 DCO 或一段 README 声明推定获得商业再许可权。协议不会转移贡献者版权。

External code contributions enter the public AGPL version. Before merging, obtain explicit acceptance of the [CLA](../CLA.md) to retain alternative licensing rights. Do not infer relicensing permission from a DCO or README notice alone. Contributors keep their copyright.

ThinkReel 名称和标识不因代码许可证自动授予商标授权。普通输出作品由其实际内容和素材许可决定权利，不因生成工具的代码许可自动要求开源。

The code license does not grant trademark rights to the ThinkReel name or marks. Rights in generated works depend on their content and inputs, rather than automatically inheriting the tool's code license.
