# 社会系统 P0 交付状态

2026-12-05。当前提交具备独立设计审查条件。社会系统候选 0.1.0 尚待独立审查、跨系统复核及项目负责人明确批准。P1 未启动，正式工程验收仍为 NOT RUN。

## 基线与读取登记

保存的 Cloud 环境对应仓库 EugeneGao-nju/Autolife--game_version。开始时工作区干净，本地 work 为指定场景基线，本地 origin/main 缓存落后。远端查询和 fetch 后，main 为 `9d32e570955683b0b987d99d79813e05c1e1ea82`，恰为指定冻结点，祖先检查退出 0，无后续合法修订。开始时本地、远端均无同名分支，所有状态无同头 PR。设计分支 `docs/p0-social-system` 从该 main 建立。下表均读取该快照，最后变更提交供定位；冻结状态以当前发布记录为准。

| 文件 | 版本或状态 | 最后变更提交 | 适用章节 |
|---|---|---|---|
| `AGENTS.md` | 仓库约束 | `cfcb05f4f544f4075208de045a90d480bb2c9d2b` | 范围、文件环境、合成验证与交付 |
| `docs/REPOSITORY_LAYOUT.md` | 0.1.0 | `cfcb05f4f544f4075208de045a90d480bb2c9d2b` | 目录责任、P0、数据规则 |
| `docs/TECHNICAL_DESIGN.md` | 0.1.0 草案 | `64bf20c2f1c293db3b56cfccb9b81408a9016d44` | §2–8、§11–13；总体依赖、协议与工程门 |
| `docs/adr/ADR-002-game-framework.md` | 草案 | `9a99819cb7ba509a2c28520c45e722aeabc07e93` | 选型、原型隔离及回退 |
| `docs/design/WORLD_ARCHITECTURE.md` | v1.0 | `10a73003003fd4f73e1268838d83206f97c5ee3b` | §3–8、§10–11；W-008/009/011/017–029/034–044 |
| `docs/design/MAP_SYSTEM.md` | v1.0.0 | `28d3c994b3cf887c92788f129fbf8b273f686000` | §2–6；坐标、占用、交互与边界 |
| `docs/design/MAP_DATA_CONTRACT.md` | v1.0.0 | `28d3c994b3cf887c92788f129fbf8b273f686000` | §1–8；模板、物件及恢复版本 |
| `docs/design/MAP_COMMAND_CONTRACT.md` | v1.0.0 | `28d3c994b3cf887c92788f129fbf8b273f686000` | §1–4；授权、幂等以及 M07–M10 |
| `docs/design/TILED_COMPATIBILITY.md` | v1.0.0 | `28d3c994b3cf887c92788f129fbf8b273f686000` | §2–4；地图输入矩阵/冻结验收边界 |
| `docs/design/SCENE_SYSTEM.md` | v1.0.0 | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` | §1–10；权威、归档、法则及阶段 |
| `docs/design/SCENE_DATA_CONTRACT.md` | v1.0.0 | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` | §1–7；注册表、冻结、保留引用、退出义务 |
| `docs/design/SCENE_COMMAND_CONTRACT.md` | v1.0.0 | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` | §1–7；统一行动、依赖、读隔离及恢复 |
| `docs/design/SCENE_DECISIONS.md` | v1.0.0-rc.1 历史原表 | `624e382c946cabac3d71c6cb93f9ee60816c7e76` | S04–S10，结合现行 v1.0.0 补充 |
| `docs/design/SCENE_REVIEW_RESOLUTION.md` | v1.0.0 | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` | D04/D09/D11/D14、X1、R06/R07/R10/R14 |
| `docs/test/SCENE_ACCEPTANCE.md` | v1.0.0 | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` | §1–5；G-S04A/B、RC3-04/06–11 |
| `docs/test/MAP_ACCEPTANCE.md` | v1.0.0 | `28d3c994b3cf887c92788f129fbf8b273f686000` | §基础/补充/rc.3，T18–24、T30–39 |
| `contracts/map.schema.json` | schema 2 Draft 2020-12 | `10f791071b273c5a41a8a72848b4b887d7088dc3` | 模板、栅格与权威空间锚点 |
| `contracts/map_object.schema.json` | schema 2 Draft 2020-12 | `10f791071b273c5a41a8a72848b4b887d7088dc3` | 物件、交互点、组件及渲染 |
| `contracts/scene.schema.json` | schema 4 Draft 2020-12 | `b302bd00b3c487bb60bb469c867e2d54456f3f14` | 注册表、Portal、D14、历史标识 |
| `docs/releases/SCENE_SYSTEM_V1.0.0_FREEZE.md` | v1.0.0 | `f1c2b77d4e8b1f1c533c5789692bb98be5ca446b` | 冻结批准、基线及实施门 |
| `docs/test/MAP_DESIGN_REVIEW_FINAL.md` | 地图最终独立审查 | `10f791071b273c5a41a8a72848b4b887d7088dc3` | 运行地图回归的命令与冻结证据 |
| `docs/test/SCENE_RC4_INDEPENDENT_REVIEW.md` | rc.4 独立审查 | `50d2643adf21b6cae9b86fcea5e44278d5e96bb8` | 引用承认的回归探针与结果边界 |
| `prototypes/phaser-spike/README.md` | P0-02 原型 | `b17b5d1c26c1cbded2d512940db71d98b4219f06` | 安装与回归入口 |

## 继承与冲突

- TDD §8 的较早有限补算建议依从已确认 W-008，社会/认知无停机补做，TIME 仅能执行批准的自然白名单。TDD §6 行动状态机为概述，社会遵从冻结的接受与终结语义，ACTION 负责统一状态机及细化。
- W-034 与地图 M10 记录基础四权；SCENE S0707/R14 明确场景另有访问和处置权。社会沿用场景的六项独立检查，WORLD_RULES 复核通用授权接口，保留原地图验收。
- 场景原始决策表仍带 rc.1 页首旧状态。按 v1.0.0 冻结记录和规范性补充使用 D04/D09/D11/D14、X1 与 R07/R10。场景 v4 与地图/物件 v2 分别解释，无 Schema 因本任务变更。
- 全球/局部/社会与工程硬限制边界、角色授权和 D09 持续退出要求同时满足才可写入。SOC-I04/I09 须复核策略到期、组织解散与替代保障联合计划，任何现有保障不能被角色撤销隐式删除。
- 候选规则选型、表决门槛、关系数值及账本设计见 [SOC-D01–25](../design/SOCIETY_DECISIONS.md)。SOC-I01–11 的真正未决项包括主体与生命周期绑定、统一动作与有效时序、RULES 治理实现、读隔离、真实认知桥及联合持久化、建设资源、地图和场景验收联接、API 传输与免费服务证据。未采纳其他草案作为冻结契约。

## 执行证据

Python 3.12.14，SQLite 3.53.1；既有 Schema 探针使用 jsonschema 4.26.0，地图坐标对照使用 Node v24.22.3 原生 TypeScript 类型擦除。社会无新增依赖。临时 SQLite 使用系统临时目录并在用例结束清理，回归日志位于原型受忽略的 .work。

| 命令（仓库根执行） | 退出码及证据 |
|---|---|
| `python3 prototypes/phaser-spike/tests/society_review/society_reference_assertions.py` | 0；36/36；SOC-T30 六处 SQLite 回滚且重开重放一次提交，T32 恢复不回滚外部占额，T35–36 逐接收者效果及 ACK |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py` | 0；27 组 |
| `node prototypes/phaser-spike/tests/map_review/coordinates.ts prototypes/phaser-spike/tests/map_review/vectors.json > prototypes/phaser-spike/.work/typescript-output.json` | 0；32 项坐标输出供 Python 逐向量复验 |
| `python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/typescript-output.json` | 0；34 组；第一次漏传生成文件以 1 退出，补齐正式参数重跑通过 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 0；43 组 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 0；8 组 |
| `git diff --check`、`git diff --cached --check` | 0；空白及补丁检查 |
| 对比基线与暂存树已有路径的文件模式及 blob，检查 SOC-D/I/T 编号连续且各行可追踪 | 0；仅新增六文件，全部原有文件及冻结契约 blob 未变；25/11/36 各唯一且完整 |

原型已有 Python pytest、Vite 构建和浏览器 E2E 未执行。本 Cloud 未配置锁定的原型 .venv、pytest 和 node_modules。本轮正式生产模块、原型执行入口、依赖清单及 CI 均未改动；已执行的地图/场景探针覆盖现有冻结契约参考回归。

参考模型首次运行捕获初始化水位在重开时重复插入，修正后 36 项复跑通过。仍需工程联验真实供应商及计量、并发与崩溃恢复、退出公平性、联合快照、逐收件者隔离及 0 的完整认知桥。模型配额与日窗均为待复核候选。

## 交付范围

本文件连同三份设计文档、[逐项验收](SOCIETY_ACCEPTANCE.md)和 [参考探针](../../prototypes/phaser-spike/tests/society_review/society_reference_assertions.py)共六项。参考代码沿用既有 `prototypes/phaser-spike/tests/*_review/` 约定，无生产导入点。提交 SHA 及 Draft PR 由 Git 历史和 GitHub 记录提供。
