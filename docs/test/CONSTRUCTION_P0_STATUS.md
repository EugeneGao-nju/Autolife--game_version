# 建设 P0 执行记录 v0.1.0

**Proposed / P0 Design Candidate**。离线参考结果已记录，正式工程验收 **NOT RUN**。

## 基线与范围

托管 Codex Cloud 环境 Autolife--game_version，仓库 EugeneGao-nju/Autolife--game_version。起始工作区干净。远端 `main` 与指定场景冻结基线均为 `9d32e570955683b0b987d99d79813e05c1e1ea82`，祖先检查退出 0，无新增合并差异。从该基线建立 `docs/p0-construction-system`，建立前同名分支及 PR 均未发现。最终差异仅包括本候选新增的六份文档和两份合成验证脚本。

核对 [目录规范](../REPOSITORY_LAYOUT.md)、[TDD](../TECHNICAL_DESIGN.md)、[世界架构](../design/WORLD_ARCHITECTURE.md)、[地图规范](../design/MAP_SYSTEM.md)、[场景冻结记录](../releases/SCENE_SYSTEM_V1.0.0_FREEZE.md)、地图/场景数据及命令契约、负责人决定与补充规范、三份 Draft 2020-12 Schema 和适用验收追踪。施工蓝图只描述新增领域数据，本轮选用文字逻辑模型和合成夹具，未另立 Schema。12 项 C 均为 Proposed，8 项 CQ 开放，10 项 CI 待联合确认。[追踪](CONSTRUCTION_TRACEABILITY.md)

## 并行设计差异

[WORLD_RULES PR #9](https://github.com/EugeneGao-nju/Autolife--game_version/pull/9) 尚未合入。保留其记录的 WR-D01–05，具体跨领域候选仍按冻结基线复核。并行独立审查分支读取到 `622a3e2200a8fb2cbbf4031c8a9386cc205ae543`，其中 B05、M02–M05 与本候选门直接相关。ENTITY 分支头同 `main`，未见独立提交。

| 差异或风险 | 最小联合修订建议 |
| --- | --- |
| WORLD_RULES §8/WR-I08 的资源事实持有者描述可歧解为建设持有库存；正式归属尚无定案 | 把接口描述限定为建设提交材料与容量需求、持有权威租约引用并参与同库结算；实体、行动、法则和社会明确每类资源持有者、不可逆点与并发断言。CQ-003。 |
| WORLD_RULES 提交时复核可能按工作者现实处理时刻取规则，与 D13 有效前态冲突 | 增补规则调用的有效序位和权威版本需求，撤权或改规则不得损坏现存 D09/D10 承诺，原子迁移或拒绝。CQ-002/005。 |
| WORLD_RULES 公开接口重放、隐藏投影与来源入口需要与冻结规则一致 | 复用先世代后幂等、旧回执重鉴权和 G-S04A/B；把后台、映射、导入、恢复均纳入真实入口验收。CQ-004/006/007。 |

冻结世界、地图及场景间未发现需要修改上游文件的建设阻塞。本候选记录差异，跨领域修订由责任系统评审批准。

## 复验命令与结果

从仓库根执行，表内缩写 `$P` 为 `prototypes/phaser-spike`，`$W` 为 `$P/.work/construction`，临时产物均不提交。环境 Python 3.12.14、SQLite 3.53.1、jsonschema 4.26.0（既有探针）、Node 24.22.3、TypeScript 5.8.3（客户端锁版本）。新断言仅依赖标准库。原型测试环境在 `$W/venv`，用 `$P/server/requirements.lock` 安装，pytest 9.0.3。

| 命令 | 退出及证据 |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s "$P/tests/construction_review" -v` | 0，14 tests，含五个提交前故障点、两连接并发、重开重放与时间线隔离 |
| `python3 "$P/tests/map_review/legacy_probe.py"` | 0，27 组；含固定哈希的公开 Tiled TMX |
| `python3 "$P/tests/map_review/verify_docs.py"` | 0，20 地图、44 世界及 33 Tiled 条款和 M01–13 |
| `NPM_CONFIG_CACHE="$W/npm-cache" npx --yes --package typescript@5.8.3 tsc "$P/tests/map_review/coordinates.ts" --strict --target es2022 --module commonjs --outDir "$W"` | 0 |
| `node "$W/coordinates.js" "$P/tests/map_review/vectors.json" > "$W/coordinates.json"` | 0，28 轴向和 4 镜头向量 |
| `python3 "$P/tests/map_review/rc3_probe.py" "$W/coordinates.json"` | 0，34 组 |
| `python3 "$P/tests/scene_review/rc2_probe.py"` | 0，固定历史用例及故意复现的旧反例按预期 |
| `python3 "$P/tests/scene_review/rc3_probe.py"` | 当前树初跑退出 1，历史探针要求 v3，当前采用冻结 v4。在临时 worktree 固定到 `c8ee03e`，从该目录执行相同命令，退出 0，61 组；临时树已移除 |
| `python3 "$P/tests/scene_review/rc3_independent_probe.py"` | 0，脚本读固定历史，25 项，包括复现旧候选限制 |
| `python3 "$P/tests/scene_review/rc4_probe.py"` | 0，43 组 |
| `python3 "$P/tests/scene_review/rc4_independent_probe.py"` | 0，8 项 |
| 从原型根 `PYTHONDONTWRITEBYTECODE=1 .work/construction/venv/bin/python -m pytest -q -p no:cacheprovider tests --basetemp=.work/construction/pytest` | 0，初跑 25 项原回归；加入建设断言后全量复跑退出 0，39 tests、52 subtests |
| `git diff --cached --check`、`git diff --check` | 0 |

## 证据限度与冻结前联合复核

参考模型只表示有限的已展开蓝图、格位/权利证明、两类离散退出资源和合成权威数据库。生产解析、完整编译、策略/图搜索、预约公平性及真实跨库 ACK 由各领域原门验证。SQLite 备份只验证合成世界数据隔离，完整联合快照、局部恢复、真实权限侧信道、宿主断电持久性、正式浏览器/设备、正式跨系统集成、真实认知数据与 API 联调均未执行。历史场景探针中复现旧漏洞形态的断言属于合成回归。

冻结前应评审候选与八项 CQ、确认跨系统责任和安全默认，并验收每条 CI 的正式入口及阻塞关系。优先联合验证：① ACTION/TIME/ENTITY/MAP/SCENE 对施工占用和 D09/D10 全部承诺；② ACTION/ENTITY/RULES/SOCIETY 对逐类成本、租约与六权；③ TIME/PERSISTENCE 对有效序、水位、完整前后态和三类恢复；④ PERCEPTION/COGNITION/应用对真实来源、逐收件人投递、撤权和公开隔离。G-S06 先于真实动态建设，G-S07 完成后开放相应高级能力，G-S08 留正式发布门。
