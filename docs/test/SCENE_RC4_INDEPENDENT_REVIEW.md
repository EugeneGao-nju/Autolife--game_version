# P0-SCENE-REVIEW-004 · 场景系统 rc.4 最终独立复验

复验日期 2026-12-05（Asia/Shanghai）。

## 1. 最终结论

**PASS。建议进入负责人正式批准流程。** X1–X4 及其直接关联的剩余规范问题均已闭合。现行契约为权威结算提供单一提交边界，收件人去重覆盖真实接收者，D14 在 Schema 和命令入口双层约束通行类型，决策表完整。正式工程验收保持原阶段门。

## 2. 实际审查基线

PR #4 开放，目标为 `main`，目标 SHA 为 `b188492ac45a654e62c5aed7e5f8c1a18576d41d`。远程场景分支和 PR 候选均为 `b302bd00b3c487bb60bb469c867e2d54456f3f14`。原候选 `9e0fa64ccf7d0d85b641756dd76474c082ecca8f`、原审查 `c8ee03e00cb13f26837b09ad26f96c0f229b132c` 及 PR #7 接收点 `4e659c4b0670fba8cacac5c6db13d39a5ad4b3cd` 均为祖先。PR #7 已合入场景分支。接收点至 rc.4 的 10 个差异文件属于此次限定修订。开始时工作区干净；审查分支以固定候选为父。[PR #4](https://github.com/EugeneGao-nju/Autolife--game_version/pull/4) · [PR #7](https://github.com/EugeneGao-nju/Autolife--game_version/pull/7)

## 3. X1–X4 关闭状态与证据

| 问题 | 状态 | 独立证据与判断 |
| --- | --- | --- |
| X1 权威结算原子性 | **CLOSED** | [总体 11](../design/SCENE_SYSTEM.md#L11)、[命令 5](../design/SCENE_COMMAND_CONTRACT.md#L5)、[数据 44](../design/SCENE_DATA_CONTRACT.md#L44) 与 [规范性补充 35–41](../design/SCENE_REVIEW_RESOLUTION.md#L35-L41) 一致。位置、终态、占用/预留、配额、应急/退出保障、随机结果、版本、已结算/去重、水位、回执、历史和 Outbox 同事务。逐条推进水位，提交后只进行异步投递、通知和非权威操作。未见旧分提交条款仍作为现行规则。仓库探针逐一在位置、行动/配额、水位、回执、Outbox 后注入故障，关闭重开逐表比较完整前态，后续事件逐次被阻止；完整提交后立即重开得到完整后态，重试不二次写入。补充探针在通知完全未发送时重开并重放，快照未变、回执相同。 |
| X2 收件人去重 | **CLOSED** | [命令 7](../design/SCENE_COMMAND_CONTRACT.md#L7)、[数据 46/48](../design/SCENE_DATA_CONTRACT.md#L46-L48)、[补充 65](../design/SCENE_REVIEW_RESOLUTION.md#L65) 将 `(world_id, timeline_id, event_id, recipient_id, consumer_kind, effect_domain)` 用于注册、分发、投递、Inbox、效果、ACK、重试和检查点。源事件可共享，实际收件人义务分别保存或从同提交证据无歧义重建。仓库探针的一条源事件产生同类型 A/B 两行义务，各得一次效果和 ACK；消费提交前及效果已提交、ACK 前分别模拟重开，A 重投不影响 B。撤销 A 后只屏蔽 A 的未交付副作用，B 仍收到且 A 原有记忆已保留。检查点的 ACK/Inbox/效果键集合相等。补充探针对同一事件和收件人跨两个世界、两条时间线的三组命名空间输出六条独立义务，重复插入未增行。 |
| X3 D14 类型与迁移 | **CLOSED** | [Schema 双向约束](../../contracts/scene.schema.json#L635)、[数据 26/31/48](../design/SCENE_DATA_CONTRACT.md#L26-L48)、[命令 37](../design/SCENE_COMMAND_CONTRACT.md#L37) 和 [补充 45](../design/SCENE_REVIEW_RESOLUTION.md#L45) 一致。独立矩阵对包含时间规则的 door/stairway/passage/teleport 分别执行两种模式，前三者只接受 ordinary，teleport 只接受 magic。历史 v3 接受的计时 ordinary teleport 在 v4 拒绝。导入、注册、修改、恢复、迁移均重验，参考入口拒绝非法组合且状态不变；已受理行程不能靠重标类型撤掉应急保障。迁移在副本中列出不兼容记录并经授权校验，禁止静默升级。普通通道到期样例中断于合法源格，无破裂随机结果；魔法同刻到期走破裂。格式升级合理，地图 Schema v2 与模板结构不变。 |
| X4 决策表 | **CLOSED** | [决策表 3–18](../design/SCENE_REVIEW_RESOLUTION.md#L3-L18) 的表头、分隔线及 D01–D14 连续相邻，全部为同一 Markdown 表的两个字段。逐字节核对 S01–S10，逐行比对 D01–D13 与固定 rc.3，并核对新增 D14 到追踪表的对应关系。 |

补充验收说明：RC3-04 的“同刻或晚于到期必破裂”位于魔法时序示例，RC3-10 将普通到期中断与魔法破裂分别验收，现行 D14 也明确区分。可在下次编辑时给 RC3-04 的示例加“魔法传送”前缀以便单独阅读。本项为非阻塞可读性改进，无需改变任何终态规则。

## 4. 剩余原问题的最终状态

| 编号 | 结论 | 关闭依据及冻结影响 |
| --- | --- | --- |
| R08 | **CLOSED** | X3 的类别缺口已通过 Schema 双向匹配、L2 重验和五个入口约束消除。冻结无阻。 |
| R10 | **CLOSED** | X2 的命令、数据和补充契约键统一，双接收者、授权、ACK 及检查点对照通过。冻结无阻。 |
| R12 | **CLOSED** | RC3-03/04/05/09/10/13 补同次双失效、结算五断点与重放、退路同提交、多收件人和 194 项追踪。正式用例待实施，冻结无阻。 |
| R13 | **CLOSED** | X1/X3 明确时间序、配额与终态同事务；早于到期的到达在延迟处理中仍成功，同刻到期的魔法传送破裂。冻结无阻。 |
| N03 | **CLOSED** | 同一夹具源、目标均非法，随机集为空，独立应急落点兑现；水位和提交后的回执/事件可恢复。冻结无阻。 |
| N05 | **CLOSED** | 上游保留 A/B，终态、副作用和 ACK 按实际身份分开，重试和隔离对照通过。冻结无阻。 |

R01–R07、R11、R14–R16 及 N01、N02、N04、N06、N07 保持 **CLOSED**。R09 保持 **TRANSFERRED**。

## 5. 必要回归

- **应急同次双失效**：rc.4 A 段同一事件中源格与目标格均非法、随机候选为空，到期与到达同刻时结果为 `ruptured/safe-B`。逐表回归确认终态、独占位置、占用预留解除和未消费配额释放，原请求重放仍返回同结果。
- **普通秘境既有退路**：补充探针先建立一份持久退出租约，再以同一格尝试为破裂落点分配退路。唯一约束拒绝，逐表对照完整回滚，既有退路保持。换为独立合法参考格时，两份退出租约、随机落点和 Outbox 同提交，数据库重开后义务仍各自存在。具体地图合法性与多义务服务容量的正式验收沿用 D09 和 RC3-01/02/05。
- **时间与跨世界隔离**：有效时间 8 的正常到达在处理时钟 12 仍先于时间 10 的到期；同刻破裂、前序未完成时阻止后续。消费的时间线回归及补充的世界/时间线联合键对照通过。

## 6. 194 项决策与历史证据

原 180 项决策文件与 PR #7 接收基线字节一致，原 D01–D13 的每条正文与 rc.3 固定 SHA 一致。探针确认原文与现行追踪表逐条对齐且全局 194 个编号唯一，D14 关联类型、应急及结算验收。原独立审查报告和探针按内容 diff 与接收基线一致，旧 FAIL 证据保持。世界 44 项、地图 20 项、Tiled 33 项的冻结文件与 main 基线无差异；M07–M10 和 G-S01–08（含 G-S04A/B）验收门逐行对照保持。[现行追踪](SCENE_RC4_TRACEABILITY.md)

## 7. 实际命令与结果

环境为 Linux，Python 3.12.14、Node v24.22.3、SQLite 3.53.1、jsonschema 4.26.0。探针仅操作合成数据及原型忽略目录内的临时 SQLite。

| 实际执行 | 预期和结果 |
| --- | --- |
| `gh api repos/EugeneGao-nju/Autolife--game_version/pulls/4`、同路径的 `pulls/7`、`git ls-remote origin refs/heads/main refs/heads/docs/p0-scene-system refs/heads/docs/p0-scene-review-004`、`git merge-base --is-ancestor <历史提交> b302bd0`（依次为 `9e0fa64`、`c8ee03e`、`4e659c4`） | 全部退出 0。核对结果见 §2。 |
| `git worktree add -q --detach <临时目录> c8ee03e`，在该目录分别运行 `python3 prototypes/phaser-spike/tests/scene_review/rc2_probe.py`、`rc3_probe.py`、`rc3_independent_probe.py` | 全部退出 0。历史 rc.3 文件与原候选一致并带独立探针，rc.2 脚本内部读取固定历史候选。rc.3 的 61 组及独立 25 项均命中预期，包含旧反例复现。完成后移除临时 worktree。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 退出 0，43 组（A 15、B 8、C 16、D 4）。实际执行 Draft 2020-12 元校验、13 个内部引用解析、类型正反例、五个 SQLite 故障断点、投递及决策回归。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 退出 0，8 项补充断言。覆盖已有退路争用、成功退路联合提交、通知丢失与重放、世界与时间线消费键，以及 4 类通道的计时矩阵。 |
| `git diff --check b188492..b302bd0`、`git diff --check 4e659c4..b302bd0`、`git diff --cached --check` | 均退出 0。候选差异与独立交付无空白问题。 |
| `git diff --exit-code b188492..b302bd0 -- AGENTS.md docs/TECHNICAL_DESIGN.md docs/REPOSITORY_LAYOUT.md docs/adr docs/design/WORLD_ARCHITECTURE.md docs/design/MAP_SYSTEM.md docs/design/MAP_DATA_CONTRACT.md docs/design/MAP_COMMAND_CONTRACT.md docs/design/TILED_COMPATIBILITY.md docs/test/MAP_ACCEPTANCE.md docs/test/MAP_DESIGN_REVIEW_FINAL.md contracts/map.schema.json`；对 `4e659c4..b302bd0` 另比较负责人原决策、历史审查报告与探针 | 退出 0。上位冻结资料、历史决策与证据未被改写。 |

[本轮补充探针](../../prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py) · [候选参考探针](../../prototypes/phaser-spike/tests/scene_review/rc4_probe.py)

## 8. 剩余冻结阻塞

**无。** X1 的两种提交解释和 X2 的两种身份键解释已在现行契约中统一，X3 的双向约束及旧版迁移边界明确，X4 连续渲染已核实。

## 9. 实施移交与验收门

| 阶段 | 职责及门槛 |
| --- | --- |
| P1/P2 · G-S01/02/03，M07–M09，RC3-03/04/10 | ACTION、TIME、MAP、SCENE、PERSISTENCE 完成正式调度、锁内权限/版本检查、索引及故障重放。真实跨场景操作以单一确认位置、完整前/后状态和合法有效序为前置。 |
| P2/P3 · G-S04A/B、M10、RC3-08/09 | 应用层、RULES、PERCEPTION 分阶段完成实际资源取回、重定向/缓存和计时差分；COGNITION 实际多收件人投递及撤权，失败时不开放相应功能。 |
| P4/P6 · G-S06/08、M08、RC3-09/11 | PERSISTENCE、COGNITION 完成正式联合快照、人格及游标协调、已发未确认义务回放、失败回退。验证不通过不切换或发布。 |
| P5/P6 · G-S07/08、RC3-01/02/05/06/07 | SCENE、ACTION、RULES、MAP 实施共享出口长期公平、容量与批量归档恢复。按全体合法退路与全有全无事务验收。 |

本轮只运行离线参考模型，正式引擎、生产数据库并发、真实缓存和计时、认知投递、联合存档、编辑器以及设备压力测试仍待各阶段验收。

## 10. 负责人新增决策

无。D14 已给出适用边界，无需另选普通传送门的特殊规则。

## 11. 冻结建议

**建议进入负责人批准流程并批准 v1.0.0 设计冻结。** 本结论只覆盖 P0 设计契约与证据。正式冻结、合并 PR #4 和启动后续阶段由负责人另行批准。

## 12. 交付

独立分支 `docs/p0-scene-review-004` 只交付本报告与独立补充探针，目标为 `docs/p0-scene-system`。提交 SHA、PR 链接与工作区状态由交付回执核实。
