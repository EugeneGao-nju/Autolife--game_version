# 认知桥接 P0 状态 v1.0.0-rc.1

**Proposed / P0 Design Candidate** · 2026-12-05

仓库 `EugeneGao-nju/Autolife--game_version`，Cloud 环境 `ccarenv_b64_Y2NhcmVudl9mODE4MTA5OGNhNGM4MTkxOWJhNGVhMjYzYTNlZjEyZA`，匹配既有游戏检出。远端 `main` 核对为 `9d32e570955683b0b987d99d79813e05c1e1ea82`，即场景冻结基线。分支 `docs/p0-cognition-bridge`。引擎和旧核心未运行。仓库追踪的 Python 业务文件属原型；原认知源码及其当前 schema、锁/调度和文件边界未核实。TDD 的历史参数不作为代码运行事实。

## 来源与影响

各路径从上述基线读取。下表后附每份文件的最后变更 SHA，便于区分基线引用与实际文件版本。

| 文件或版本 | 对设计的约束 |
|---|---|
| AGENTS.md、REPOSITORY_LAYOUT | 测试沿用 `prototypes/phaser-spike/tests/<module>_review/`，与 map_review、scene_review 一致；只增加隔离探针，保持正式实现目录及既有原型内容。Python 临时目录只保存测试合成数据，自动清理。 |
| TECHNICAL_DESIGN v0.1.0、ADR-002 | R06/R09、§2/6/8 确立实际产出映射、原核心/DeepSeek、分时钟和跨库恢复。ADR-006 应用协议仍待定。 |
| WORLD_ARCHITECTURE | 完整继承 W-001–044。W-008/009 停机及从属活动，W-013/018 身体分离，W-024–029 感知/证据/传播/人格，W-038/040/041/043 联合恢复及单权威。 |
| MAP_SYSTEM、MAP_DATA_CONTRACT、MAP_COMMAND_CONTRACT v1.0.0 | 保留 20 项，MAP Schema v2，L1/L2/L3、稳定 ID、占用/预留、事务和分域版本。M07–M10 原阶段门生效；对角色只用裁剪结果。 |
| TILED_COMPATIBILITY、MAP_ACCEPTANCE | Tiled 1.11.2、F01–F33，不变更编译或模板格式；T30–32/T39 的幂等、恢复和读隔离继续有效。 |
| SCENE_SYSTEM、SCENE_DATA_CONTRACT、SCENE_COMMAND_CONTRACT、SCENE_DECISIONS、SCENE_REVIEW_RESOLUTION v1.0.0 | 194 项原决策及 D01–14。D01–03/07/09–10/12–14 的准入、额度、保障与有效时序均消费既有权威；D04–06/11 只采信提交结果，D08 权限受原矩阵限制。X1 完整同库结算，R07 裁剪、R10 六字段消费。禁止把归档、门动画和管理数据直接变成经历。 |
| SCENE_ACCEPTANCE、冻结报告、场景 Schema v4 | G-S01–08、G-S04A/B 与 RC3-08/09/11 原门。不接管注册表或在途状态，仍执行原工程门。 |
| map/map_object/scene Schema | Schema 只定义各自结构。桥只引用经权威验证记录；不通过 Schema 验证推定授权或恢复完整。 |

## 并发协调与阻塞

并行远端 refs 仅读取设计增量及相关接口。不合并，也不继承其批准状态。

| 分支 | 当前对接焦点 |
|---|---|
| action-system | 统一入口、接受/终态和六字段反馈 |
| construction-system | CI-08 来源、授权及写入职责 |
| entity-system | E-I08 实体出处与桥映射分工 |
| perception-system | PI-08 授权感知及逐键效果 |
| persistence-system | PS-I08 联合一致性、文件阶段 |
| social-system | SOC-I06 传播及居民独立权限 |
| world-rules | WR-I10 规则裁剪及非亲历标记 |

| 条款 | 严重程度与归属 | 发现及推荐处理 |
|---|---|---|
| MAP_COMMAND_CONTRACT M10 与 SCENE R14/D08 | 高，WORLD_RULES / ADR-006 | MAP 提供面写“四种权利”，场景要求六权独立。桥透传目的和可信主体，由规则协调分域判定；正式复核前禁止用 MAP 接口范围替代场景六权。 |
| SCENE R10 / RC3-09 | 高，PERSISTENCE / WORLD_RULES / 旧核心 | 待跨库授权校验与提交之间的撤权竞态协调；联合审查确定栅栏/epoch 及失败关闭。 |
| W-029 / R-002 / SCENE §7 | 高，旧核心 / PERSISTENCE | 旧源码未核实，安全窗口、文件替换和 Inbox 边界未证明。先固定源码和 schema，并用合成副本测试并发及故障。 |
| ENTITY E-I08 / CB-X03 | 中，ENTITY / COGNITION | 草案术语“映射结果”可能与桥关联重叠；ENTITY 拥有实体与权威落地回执，桥拥有关联及待处理意图，协调唯一事实来源。 |
| SCENE R07 / G-S04A | 高，应用 / WORLD_RULES | 缺真实协议和差分计时证据；先确认授权读面、缓存范围和令牌生命周期。 |

未发现必须改写冻结内容的冲突。正式编解码、所有者确认、性能、真实设备、集成与迁移仍待相应阶段。外部调用结果未知、身份文件刷盘、来源权限传播均存在尚需实测的失败窗口。

## 冻结前质量门

| 门 | 实际状态 |
|---|---|
| G-CB01 | 候选保留原循环与 DeepSeek，旧源码兼容性待核实。 |
| G-CB02 | 新增文件与基线对照通过，冻结文件零改动；独立一致性复核待执行。 |
| G-CB03 | P0 28/28 PASS，命令和逐项结果见 [验收](COGNITION_BRIDGE_ACCEPTANCE.md)。 |
| G-CB04 | 待接口双方逐项复核，见 [CB-X01–12](../design/COGNITION_BRIDGE_CONTRACT.md#跨系统接口登记)。 |
| G-CB05 | 隐私、来源、人格及恢复反例已跑对应合成语义，正式读隔离及联合恢复待验。 |
| G-CB06 | 独立设计审查及阻塞关闭待执行。 |
| G-CB07 | 等待负责人明确冻结批准。 |

M07–M10、G-S01–08 和 G-S04A/B 继续按原顺序。正式工程验收 **NOT RUN**。没有接入真实智能体、认知数据库、身份证明文件、对话、快照或模型 API；没有运行旧核心 dry-run、ping、round、reflect 或执行人格迁移。

## 文件版本清单

| 路径 | 文件最后变更 SHA |
|---|---|
| `AGENTS.md` | `cfcb05f4f544f4075208de045a90d480bb2c9d2b` |
| `docs/TECHNICAL_DESIGN.md` | `64bf20c2f1c293db3b56cfccb9b81408a9016d44` |
| `docs/REPOSITORY_LAYOUT.md` | `cfcb05f4f544f4075208de045a90d480bb2c9d2b` |
| `docs/adr/ADR-002-game-framework.md` | `9a99819cb7ba509a2c28520c45e722aeabc07e93` |
| `docs/design/WORLD_ARCHITECTURE.md` | `10a73003003fd4f73e1268838d83206f97c5ee3b` |
| `docs/design/MAP_SYSTEM.md` | `28d3c994b3cf887c92788f129fbf8b273f686000` |
| `docs/design/MAP_DATA_CONTRACT.md` | `28d3c994b3cf887c92788f129fbf8b273f686000` |
| `docs/design/MAP_COMMAND_CONTRACT.md` | `28d3c994b3cf887c92788f129fbf8b273f686000` |
| `docs/design/TILED_COMPATIBILITY.md` | `28d3c994b3cf887c92788f129fbf8b273f686000` |
| `docs/design/SCENE_SYSTEM.md` | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` |
| `docs/design/SCENE_DATA_CONTRACT.md` | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` |
| `docs/design/SCENE_COMMAND_CONTRACT.md` | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` |
| `docs/design/SCENE_DECISIONS.md` | `624e382c946cabac3d71c6cb93f9ee60816c7e76` |
| `docs/design/SCENE_REVIEW_RESOLUTION.md` | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` |
| `contracts/map.schema.json` | `10f791071b273c5a41a8a72848b4b887d7088dc3` |
| `contracts/map_object.schema.json` | `10f791071b273c5a41a8a72848b4b887d7088dc3` |
| `contracts/scene.schema.json` | `b302bd00b3c487bb60bb469c867e2d54456f3f14` |
| `docs/test/MAP_ACCEPTANCE.md` | `28d3c994b3cf887c92788f129fbf8b273f686000` |
| `docs/test/SCENE_ACCEPTANCE.md` | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` |
| `docs/test/SCENE_RC4_TRACEABILITY.md` | `b302bd00b3c487bb60bb469c867e2d54456f3f14` |
| `docs/test/SCENE_RC4_INDEPENDENT_REVIEW.md` | `50d2643adf21b6cae9b86fcea5e44278d5e96bb8` |
| `docs/test/SCENE_RC4_REVISION_REPORT.md` | `b302bd00b3c487bb60bb469c867e2d54456f3f14` |
| `docs/releases/SCENE_SYSTEM_V1.0.0_FREEZE.md` | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` |

## 协调快照 SHA

- `docs/p0-action-system` · `843c79ea400768a9557f4072bb43195052c76497`
- `docs/p0-construction-system` · `308d5c6950832e0f90ba7849de7f1a4dc1296afa`
- `docs/p0-entity-system` · `8faa8b3040c43c58fe3147eaf9bfc2400431f9f0`
- `docs/p0-perception-system` · `2f97adfe1ec656b188af654c76550d682eb6d0fa`
- `docs/p0-persistence-system` · `1d79d3f5d578b711e7996d5dcffd6001feecc403`
- `docs/p0-social-system` · `7e9f1c295f141815b09fe0a836e60ee6c31b03a2`
- `docs/p0-world-rules` · `6d6f3f0f01945df8bce48280de8ea999b879ca2b`

## 复验环境与变更检查

Python 3.12.14、SQLite 3.53.1，标准库，无新增依赖。验收命令退出 0。使用 staged diff 核对仅有 5 份 Markdown 与 1 份 Python 参考探针；`git diff --cached --check`、冻结路径差异检查以及常见密钥格式扫描均通过。没有提交测试生成数据库、隐私数据或运行产物。
