# Autolife 场景系统 v1.0.0 · P0 设计冻结记录

负责人于 2026-12-05 批准冻结。批准范围为场景系统 P0 设计、逻辑契约与验收门。正式工程与生产验收仍按 P1–P6 执行，正式用例状态为 NOT RUN。

## 依据及合并记录

| 项目 | 记录 |
| --- | --- |
| 冻结前 main 基线 | `b188492ac45a654e62c5aed7e5f8c1a18576d41d` |
| 获批 rc.4 候选 | `b302bd00b3c487bb60bb469c867e2d54456f3f14`，[修订报告](../test/SCENE_RC4_REVISION_REPORT.md) |
| 独立复验 | `50d2643adf21b6cae9b86fcea5e44278d5e96bb8`，PASS，[复验报告](../test/SCENE_RC4_INDEPENDENT_REVIEW.md) |
| PR #8 接收 | 合并至 `docs/p0-scene-system`，`41980d69c7e1df4eaa8e789a6aaf9a6fa4a217b8) |
| PR #4 冻结入库 | 目标为 `main`，[GitHub 合并记录](https://github.com/EugeneGao-nju/Autolife--game_version/pull/4)保存最终合并提交 SHA。 |

X1–X4 及 R08、R10、R12、R13、N03、N05 均已 CLOSED，无剩余 P0 冻结阻塞。R09 按既定职责移交。历史独立审查结论和探针保留。正式版采用已复验的场景注册表 Schema v4。冻结记录提交只更新发布状态和索引，保留 Schema、规则、验收断言及探针原文。

## 决策及质量门

- 场景 194 项负责人决策，包括 S01–S10 的 180 项及 D01–D14。[决策追踪](../test/SCENE_RC4_TRACEABILITY.md)
- 世界 44 项、地图 20 项及 Tiled 33 项按既有基线保留。既有地图 M07–M10、场景 G-S01–G-S08 及 G-S04A/B 按原门顺序验收。[地图命令契约](../design/MAP_COMMAND_CONTRACT.md) · [场景验收标准](../test/SCENE_ACCEPTANCE.md)
- 冻结版本入口。[总体规范](../design/SCENE_SYSTEM.md) · [数据契约](../design/SCENE_DATA_CONTRACT.md) · [命令契约](../design/SCENE_COMMAND_CONTRACT.md)

## 后续实施任务

| 阶段 | 责任与验收重点 |
| --- | --- |
| P1 | MAP、ENTITY、ACTION、RULES 落实基础格位、占用、授权及地图输入校验，保留 Tiled 完整矩阵门。 |
| P2 | SCENE、MAP、ACTION、TIME、PERSISTENCE 完成场景连接、权威结算/恢复及调度。RULES 和应用层通过 G-S04A 后方可开放相应真实查询及资源取回。 |
| P3 | PERCEPTION、RULES、COGNITION 验证 G-S04B、实际多收件者投递、撤权及缺失观察，依既有合成标识验收。 |
| P4 | PERSISTENCE、COGNITION 校验联合检查点、人格文件、游标及未确认义务；按上位规范验收正式垂直切片。 |
| P5 | SCENE、MAP、RULES、ACTION、TIME 验收普通秘境共享出口的长期公平性、容量、续接及批量归档/建设。 |
| P6 | PERSISTENCE、TIME、COGNITION 验收局部恢复、完整恢复与独立分支、失败回退及正式发布。 |

实施阶段按负责人安排启动。失败时保持对应功能关闭或维持已获验证的权威状态。
