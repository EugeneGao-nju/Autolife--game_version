# P0-SCENE-FIX-004 · 场景系统 rc.4 最小修订与编制方复验

2026-12-05（Asia/Shanghai）。结论 **READY FOR INDEPENDENT REVIEW**。本页记录编制方的修订和有限参考模型，独立复验与正式冻结待办。

## 1. 基线和接收

核实 PR #4 开放，候选 `9e0fa64ccf7d0d85b641756dd76474c082ecca8f`，目标 main `b188492ac45a654e62c5aed7e5f8c1a18576d41d`。PR #7 提交 `c8ee03e00cb13f26837b09ad26f96c0f229b132c` 的父提交与候选一致，差异仅独立复审报告及独立参考探针。以合并提交 `4e659c4b0670fba8cacac5c6db13d39a5ad4b3cd` 接收到 `docs/p0-scene-system`；以该合并为修订父基线。[PR #4](https://github.com/EugeneGao-nju/Autolife--game_version/pull/4) · [PR #7](https://github.com/EugeneGao-nju/Autolife--game_version/pull/7) · [原独立复审及 FAIL 结论](SCENE_RC3_INDEPENDENT_REVIEW.md)

## 2. X1–X4 修订对照

| 问题 | 本次修订与规范位置 | 复验证据 |
| --- | --- | --- |
| X1 Blocker | [补充规范 X1](../design/SCENE_REVIEW_RESOLUTION.md#x1--唯一结算提交边界)、[命令契约 §1](../design/SCENE_COMMAND_CONTRACT.md#1-信封与处理)、[数据权威 §7](../design/SCENE_DATA_CONTRACT.md#7-领域权威与写入接口)、RC3-03/04/05 统一规则。有效结算在同一事务写位置、行动、占用、保障、配额、随机结果、版本、结算/去重、水位、回执、历史和 Outbox。提交后执行投递及非权威操作。 | 探针 A 共 15 组。位置、行动/配额、水位、回执及 Outbox 后分别故障注入，重开对照全部表的原状态，后续事件逐次被拒绝。成功到达后立即关闭，重开比对所有表的完整后态并重复原请求。另测延迟早到、同刻到期、源与目标同时非法时用应急、普通到期中断，以及秘境落点和退出租约同成同败。 |
| X2 Blocker | [补充规范 R10](../design/SCENE_REVIEW_RESOLUTION.md#r10-投递与检查点)、[命令契约 §1](../design/SCENE_COMMAND_CONTRACT.md#1-信封与处理)及数据权威消费行统一 `(world_id, timeline_id, event_id, recipient_id, consumer_kind, effect_domain)`。源事件可共享，持久义务可按稳定证据重建，每位收件人拥有独立授权与 ACK。 | 探针 B 共 8 组。上游登记一个源与两个同类型收件义务。分别注入消费提交前和 ACK 前故障后重开，重投 A 只确认 A，B 仍独立取得效果。仅撤销 A 时 A 未交付内容被抑制、已有记忆保持、B 正常交付。另测时间线和检查点 ACK/Inbox/效果三方键一致。 |
| X3 High | [D14 类型约束](../design/SCENE_REVIEW_RESOLUTION.md#d14--传送类型边界)、[数据契约 §6](../design/SCENE_DATA_CONTRACT.md#6-注册表字段约束)、[命令契约 §7](../design/SCENE_COMMAND_CONTRACT.md#7-rc4-受保护写入与授权视图)及 Schema 双向约束。普通门、楼梯和道路/边界 passage 保留时间语义，magic teleport 按 D06/D10/D12/D13。所有入口及在途限制适用。 | 探针 C 共 16 组。Draft 2020-12、13 个不同本地引用；物理通道三种正例、反向三种负例、计时 ordinary/magic 正例，以及 v3 原反例对照。五种入口的参考校验均拒绝非法记录；带合法 ordinary 类型的修改也不能改变已接受的在途魔法行程。另验显式批准迁移。 |
| X4 Low | [补充决议登记](../design/SCENE_REVIEW_RESOLUTION.md)中 D01–D14 共用同一表头，保留 D01–D13 原句。[194 项追踪](SCENE_RC4_TRACEABILITY.md)追加 D14。 | 探针 D 共 4 组，验证 194 项原文和唯一编号、14 行连续渲染、G-S 与 M07–M10 门保持、现行契约不再使用旧冲突句。 |

## 3. 前轮状态与本轮范围

| 原编号 | 编制方证据状态 |
| --- | --- |
| R01–R07、R11、R14–R16；N01、N02、N04、N06、N07 | 保留上一轮 CLOSED，旧探针按固定候选回归。 |
| R08 | 类型双向约束及 L1/L2 和所有入口的义务已明确。X3 的剩余规范口按 D14 收口，待独立确认。 |
| R10、N05 | 实际收件人键及全链路持久义务已统一，旧按类别吞收件人反例有针对性正向对照。待独立确认。 |
| R12 | RC3-03/04/05/09/10/13 补逐点故障、上游注册和下游去重、独立撤权、应急与退路原子性、类型及 194 追踪。待独立确认。 |
| R13、N03 | X1 的事务边界与 D14 的到期规则均收口，D09–D13原机制保持；冻结前仍待独立确认。 |
| R09 | 仍 TRANSFERRED，维持原 TIME/ACTION/PERSISTENCE 职责与 G-S03/G-S08。 |

## 4. 格式版本、工程解释与移交

场景注册表 Schema 由 v3 升 v4，因为 v3 可接受 ordinary + teleport，而 v4 拒绝，该输入集合的收紧需显式版本辨识。模板映射、通道枚举、地图 Schema v2 保持。旧包在隔离副本按授权迁移，报告非法记录及字段路径；规范不推断魔法能力、不接纳未验证的旧行程。持久水位按有效时刻、同刻优先级、接纳序号与事件 ID 表示，参考模型逐条推进，无异步副水位。收件人义务可以分别保存，也可以由同提交的稳定收件名单和消费域无歧义重建；参考 SQLite 实现选择分别保存以演示避免上游漏件。副作用与 Inbox 同事务，ACK 在效果已持久化后按键发送。

生产调度与长时公平、SQLite 索引与并发、HTTP/CDN、正式多接收者认知投递、存档、归档和 P1–P6 工程验收维持原模块及阶段门。参考探针只用合成场景及临时 SQLite，未运行生产或真实数据、真实模型 API。参考模型验证了规定断点下的不变量，未测生产并发、性能、网络或实际跨库故障。

## 5. 命令、退出状态及实际结果

环境：Linux，Python 3.12.14、SQLite 3.53.1、jsonschema 4.26.0、Node v24.22.3。历史探针在 `git worktree add --detach <临时目录> c8ee03e00cb13f26837b09ad26f96c0f229b132c` 创建的固定审查快照执行，结束后移除临时 worktree。rc.2 探针内部再读取固定 rc.2 SHA。历史记录和历史探针按原意复现旧缺陷，未被改写。

| 实际命令 | 预期 | 结果 |
| --- | --- | --- |
| `gh api repos/EugeneGao-nju/Autolife--game_version/pulls/4`、同路径 `pulls/7`、`gh pr diff 7 --name-only`、`git merge-base --is-ancestor 9e0fa64 c8ee03e` | 基线一致、PR #7 差异仅审查报告和探针 | 各退出 0。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc2_probe.py` | 固定基线回归，包括源位置及回滚 | 退出 0，原探针断言通过。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_probe.py` | 历史候选 61 组断言 | 退出 0，61 组。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_independent_probe.py` | 历史独立 25 项含旧缺陷反例 | 退出 0，25 项。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 新契约 A/B/C/D 断言 | 最终退出 0，43 组（15/8/16/4）。首次运行退出 1，数据表键字段虽相同但空格格式与精确一致性断言不同；统一三份文件中的逻辑键拼写后全量重跑通过。 |
| `git diff --check`、`git diff --cached --check`、`git diff --check 4e659c4..HEAD` | 工作差异、暂存及交付检查 | 各退出 0。 |
| `git diff --exit-code b188492 -- AGENTS.md docs/TECHNICAL_DESIGN.md docs/REPOSITORY_LAYOUT.md docs/adr docs/design/WORLD_ARCHITECTURE.md docs/design/MAP_SYSTEM.md docs/design/MAP_DATA_CONTRACT.md docs/design/MAP_COMMAND_CONTRACT.md docs/design/TILED_COMPATIBILITY.md docs/test/MAP_ACCEPTANCE.md docs/test/MAP_DESIGN_REVIEW_FINAL.md contracts/map.schema.json` | 保留上位 44 世界、20 地图、33 Tiled 要求及 M07–M10 | 退出 0，逐文件无差异。 |

[rc.4 探针](../../prototypes/phaser-spike/tests/scene_review/rc4_probe.py) · [现行验收](SCENE_ACCEPTANCE.md)

## 6. 独立复验最小范围

核对 X1 各现行条款只承认一个权威提交，依次注入五个故障点、提交后重开、阻止早期失败后跳序，并验秘境落点与退出租约同提交。核对 X2 从上游登记到两位同类型收件人各一次、只撤销 A、重放与快照键一致。核对 X3 L1/L2 两个方向、模式修改、源目标同失效、显式迁移以及 ordinary 到期和 magic 破裂不同终态。最后比对 194 项决策、X4 表格渲染和历史资料字节，不扩大既有功能范围。
