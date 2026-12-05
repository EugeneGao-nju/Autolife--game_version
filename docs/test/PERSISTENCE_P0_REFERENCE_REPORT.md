# 持久化 P0 合成参考验证报告

**CONDITIONAL PASS**，范围仅限 Proposed v1.0.0-rc.1 设计和离线参考模型。16 组通过；独立审查、依赖确认和正式工程验收未完成。采用仓库现有的 `prototypes/phaser-spike/tests/` 中独立 `persistence_review` 目录，未引入运行依赖。

## 基线与保护

任务初始本地 `work` 的 HEAD 为 `9d32e570955683b0b987d99d79813e05c1e1ea82`，工作区干净。同步后 `origin/main` 与指定冻结 SHA 完全相同，merge-base 祖先检查为 0。检查了本地分支/工作树、远端 heads 和所有 12 项既有 PR；当时目标分支及 PR 均不存在。新建 `docs/p0-persistence-system` 自该处开始。

- 依据 AGENTS、仓库布局、总体技术设计、ADR-002（ADR-004/005/006/007 只有总体设计登记）、世界架构的 W-008/W-037–044、MAP_SYSTEM/DATA/COMMAND、TILED_COMPATIBILITY、SCENE_SYSTEM/DATA/COMMAND/DECISIONS/REVIEW_RESOLUTION。
- 冻结契约为 map 和 map_object v2、scene v4。查阅地图验收、独立最终复审、场景验收、194 项 rc.4 追踪及 rc.4 修订/独立复验与冻结报告，核对 X1/X2、D01–D14、M07/M08、G-S04A/B 的现行约束和正式门。
- 草案对照限接口：WORLD_RULES `6d6f3f0`（授权排序、完整提交及规则闭包）、SOCIETY `7e9f1c2`（独立账本、六维键）、CONSTRUCTION `308d5c6`（工程租约闭包）、PERCEPTION `2f97adf`（与来源/可见投影的一致接口），ENTITY 远端当时等于冻结 main。这些草案仅为候选接口核对。ACTION、TIME、COGNITION 的正式实现契约仍未核验。
- 全基线树比较：`git diff --cached --diff-filter=CDMRTUXB --exit-code 9d32e570955683b0b987d99d79813e05c1e1ea82 --` 为 0，现有已跟踪路径无删除、修改、重命名或类型变更。另对受保护路径比较 Git tree 记录（模式、类型、blob SHA 和路径），证据见下表。保留世界 44 项、地图 20 项、Tiled 33 项、场景 194 项及历史记录。

### 文字差异与待确认

| 参考位置 | 两侧约束与差异 | 当前解释及最小后续修订 |
| --- | --- | --- |
| [TDD §8](../TECHNICAL_DESIGN.md#8-存储备份与运行环境) L180；[世界架构 §3](../design/WORLD_ARCHITECTURE.md#3-时间与演化) L29–33；[场景规范 §4](../design/SCENE_SYSTEM.md#4-s05-运行) L13 | 早期 TDD 允许「有限补算确定性的世界变化」，后续冻结 W-008 仅许可已批准白名单的有限自然环境校正。泛称可能被误读为允许补做行动。 | 本候选严格按后续 W-008 及 D13。建议在另行获批的 TDD 修订中用白名单措辞并引用 W-008；由负责人和 TIME 确认。 |
| [地图独立复审 R-M03](MAP_DESIGN_REVIEW_FINAL.md#2-五项决定的落实) L29；[地图 M07](../design/MAP_COMMAND_CONTRACT.md#4-r-m05-跨模块接口与验收门) L50；[场景补充](../design/SCENE_REVIEW_RESOLUTION.md) L28–32、39–41 | 历史探针示例清除在途预留；现行规范要求按行动恢复规则保留尚合法且必要的预留和应急/退出。历史探针不能推导统一清空政策。 | 实现以 M07/SCENE 现行条款为准。若验收团队引用旧探针作为实现门，由 MAP/ACTION/SCENE 补充适用范围。历史证据原样保留。 |

本轮未发现候选与现行冻结运行约束间的阻塞冲突。上表保留历史资料的解释差异；未修改任何上位文件和并行草案。

## 实际执行

Linux Cloud，Python 3.12.14，SQLite 3.53.1；仅 Python 标准库，SQLite 和普通临时文件夹，合成记录。GitHub 网络操作仅用于仓库交付与分支检查。

| 命令（仓库根） | 退出状态与结果 |
| --- | --- |
| `git fetch origin main`、`git merge-base --is-ancestor 9d32e570955683b0b987d99d79813e05c1e1ea82 origin/main`、`git rev-parse HEAD origin/main`（开工时） | 0；两 SHA 与指定冻结点一致。 |
| `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/persistence_review -p 'test_*.py' -v` | 0；PS-T01–16 共 16 组通过。 |
| `python3 -m json.tool contracts/snapshot_manifest.schema.json >/dev/null` | 0；Schema JSON 可解析。T09 检查清单与声明字段对应，语义探针覆盖报告路径、版本及发布，完整 Draft 2020-12 元校验和全实例验证列为后续。 |
| `git diff --check`、`git diff --cached --check` | 0；无空白差异错误。 |
| `git diff --cached --diff-filter=CDMRTUXB --exit-code 9d32e570955683b0b987d99d79813e05c1e1ea82 --` | 0；原跟踪路径未变。 |
| 受保护路径的 Git tree 比较（见下方） | 0；原文件的模式、blob SHA 与路径一致。 |

```bash
diff -u \
  <(git ls-tree -r 9d32e570955683b0b987d99d79813e05c1e1ea82 -- AGENTS.md docs contracts prototypes) \
  <(git ls-tree -r "$(git write-tree)" -- AGENTS.md docs contracts prototypes |
    awk '$0 !~ /PERSISTENCE_|snapshot_manifest.schema.json|persistence_review\//')
```

断言参见 [PS-T01–16](PERSISTENCE_ACCEPTANCE.md)。故障注入含 Outbox 唯一约束 SQL 错误、事务中五处与提交后断点、Inbox/效果中断、提交后 ACK 丢失、人格暂存/指针中断、快照发布前中断、切换准备/指针/阶段/开放后的中断。数据库重新打开用于确认逻辑前后状态。参考中断通过异常模拟；T05 实际使用活跃 WAL 和 SQLite Backup API。T09 跨库样本由实际 Backup API 捕获。在途、权利、文件阶段、世代及指针都为有限状态夹具；分支测试覆盖分叉后的命令和新记忆隔离。真实读者并发、历史义务映射、逐域重绑和所有局部恢复模式仍须工程验收。

## 保留依赖与独立审查

- ACTION/TIME 独立确认规范化、版本和重试窗口、有序前缀及 W-008 自然白名单。SCENE/MAP/ENTITY 复核 D09/D10/D13/D14、身份/容器、全量 Portal 投影和在途承诺迁移。RULES/PERCEPTION/API 要验证实际交付与撤权同序、G-S04A/B、隐私差分和计时。
- COGNITION 固定真实接入版本，核验读写/版本和人格发布接口、暂停边界、联合消费闭包、未知外部效果对账。工程验收须覆盖临时文件和缓存以及读屏障的所有入口。
- Runtime/部署对目标宿主验证 OS 进程排他及同一运行根、目录原子发布和同步、设备掉电、磁盘异常及恢复。远端备份、容量增长、认证加密和独立密钥恢复尚待 ADR-005；完整 Schema 工具验证及资源/路径的目标平台边界待验。
- 未运行正式世界、真实认知、模型调用、数据导入、生产密钥、线上安全测试或真实备份。独立审查应先复验证据、冻结文件和故障反例，再由跨系统负责人确认接口及实际工程验收门。维持 Proposed。
