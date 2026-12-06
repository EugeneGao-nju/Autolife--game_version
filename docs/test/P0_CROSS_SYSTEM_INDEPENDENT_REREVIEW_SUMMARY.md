# 九系统 P0 独立复验证据摘要

2026-12-06。此前由与设计作者分离的 Codex 只读完成独立复验。本页记录其已提供的结构化结论。文档写入者的本次核对与重跑另列。设计准备评审通过，A1/B1/C1 均 **PASS**，无新增 P0 阻塞。#10、#11、#14 沿用原独立范围 **PASS**。

## 独立复验的固定输入

独立复验报告无 head 漂移，世界、地图和场景冻结基线文档及 Schema 零差异。本轮文档写入前核对 GitHub 远端 refs 与 PR 元数据，确认 #9–18 均为本仓目标 main 的开放草案，并在固定提交上核对冻结路径零差异。#18 的本次文档提交以表中输入为直接父提交。

| 输入 | 完整 SHA |
|---|---|
| main / 冻结基线 | [`9d32e570955683b0b987d99d79813e05c1e1ea82`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/9d32e570955683b0b987d99d79813e05c1e1ea82) |
| #18 联合审查 | `ed5c430b7f8fdfa53142ad01e8b375460481ffde` · [固定版联合探针](https://github.com/EugeneGao-nju/Autolife--game_version/blob/ed5c430b7f8fdfa53142ad01e8b375460481ffde/prototypes/phaser-spike/tests/cross_system_review/probe.py) |
| #9 法则 | [`da539708f70ddb79f05354b190f891fc925b1ce5`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/da539708f70ddb79f05354b190f891fc925b1ce5) |
| #10 社会 | [`b77058240f6439bb04c5073401e9cb1ea66cc40c`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/b77058240f6439bb04c5073401e9cb1ea66cc40c) |
| #11 建设 | [`bbf5a2b07d552cd2f0a9ef6fd6bf931959c9db53`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/bbf5a2b07d552cd2f0a9ef6fd6bf931959c9db53) |
| #12 感知 | [`9672116e6b935c1b842d08a7ebcae2d46667bfeb`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/9672116e6b935c1b842d08a7ebcae2d46667bfeb) |
| #13 行动 | [`95d479a986e64d9006455d681c53915f7e8c2851`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/95d479a986e64d9006455d681c53915f7e8c2851) |
| #14 实体 | [`757519882f07f6c68e4048b0aaa77b089bbb1b3a`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/757519882f07f6c68e4048b0aaa77b089bbb1b3a) |
| #15 持久化 | [`183420802d4c81fb54c29c7d86438b56d85f2183`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/183420802d4c81fb54c29c7d86438b56d85f2183) |
| #16 认知桥接 | [`d5ce5624af26a0d06400602656b97caba7f2b149`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/d5ce5624af26a0d06400602656b97caba7f2b149) |
| #17 时间 | [`79d373f750a677e90b2235e60dbe4bc9e0387e77`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/79d373f750a677e90b2235e60dbe4bc9e0387e77) |

## 已提供的独立复验结果

| 项目 | 结论 | 观察到的合成证据 |
|---|---|---|
| A1 · TIME-ORDER/2 | PASS | 分别对到期、撤权各测两种接纳顺序，均先结算硬边界，再用原命令拒绝激活，随后使用合法独立兜底。数据库重开和原键重放没有越过前序或改写水位。 [TIME 数据契约](https://github.com/EugeneGao-nju/Autolife--game_version/blob/79d373f750a677e90b2235e60dbe4bc9e0387e77/docs/design/TIME_DATA_CONTRACT.md#time-order2--唯一的世界序位及版本切换) |
| B1 · DELIVERY-FENCE/1 | PASS | 历史合法释放保留。撤权与换代阻断未释放单位，其他合规收件人只交付一次，旧凭证重新取回被拒。两个本地子进程分别在持久提交前后退出，接管分别查无与查得持久完成证据。未知结果未自动重发。 [持久化契约 §3](https://github.com/EugeneGao-nju/Autolife--game_version/blob/183420802d4c81fb54c29c7d86438b56d85f2183/docs/design/PERSISTENCE_SYSTEM.md#3-投递撤权及真实调用) |
| C1 · PERSONA-COMPLETE/1 | PASS | 指针已换、完成标记缺失时，读、ACK 和快照仍关闭。完成前撤权复原一致旧版，完成后保留合法完成历史。混合人格或孤立 Inbox 即使通过单库完整性检查也禁止发布。 [持久化契约 §§4–5](https://github.com/EugeneGao-nju/Autolife--game_version/blob/183420802d4c81fb54c29c7d86438b56d85f2183/docs/design/PERSISTENCE_SYSTEM.md#4-人格一致读与故障恢复) |

此前独立复验的合成验证退出 **0**。TIME 12、联合 8、场景 43+8、感知 66、行动 54、持久化 16、认知桥接 28 和 RR-01 历史探针均通过。RR-01 使用旧四元排序键，只保留作历史回归见证。TIME-ORDER/2 证据来自独立 A1 用例与固定版 TIME/联合探针。 [RR-01 历史探针](https://github.com/EugeneGao-nju/Autolife--game_version/blob/da539708f70ddb79f05354b190f891fc925b1ce5/prototypes/phaser-spike/tests/world_rules_review/rr01_probe.py) · [固定版联合探针](https://github.com/EugeneGao-nju/Autolife--game_version/blob/ed5c430b7f8fdfa53142ad01e8b375460481ffde/prototypes/phaser-spike/tests/cross_system_review/probe.py)

## 本次文档写入核对

下列为文档写入者在固定工作树运行的既有合成命令，运行目录为相应仓库根。Python 3.12.14、SQLite 3.53.1。本次重跑了仓库探针。此前独立复验中的两个子进程退出见证沿用其结构化结果。

| 固定输入 | 实际命令 | 退出码 | 结果 |
|---|---|---|---|
| #18 | `python3 -B prototypes/phaser-spike/tests/cross_system_review/probe.py` | 0 | PASS，8 例 |
| #9 | `python3 -B prototypes/phaser-spike/tests/world_rules_review/rr01_probe.py` | 0 | PASS，历史 RR-01 |
| #9 | `python3 -B prototypes/phaser-spike/tests/world_rules_review/revision_probe.py` | 0 | PASS，法则参考 |
| #10 | `python3 -B prototypes/phaser-spike/tests/society_review/society_reference_assertions.py` | 0 | PASS，36 例 |
| #11 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/construction_review` | 0 | PASS，14 例 |
| #12 | `python3 -B -m unittest discover -s docs/test/perception_reference` | 0 | PASS，66 例 |
| #13 | `python3 -B -m unittest discover -s tests/fixtures/action_p0` | 0 | PASS，54 例 |
| #14 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/entity_review` | 0 | PASS，48 例 |
| #14 | `python3 -B prototypes/phaser-spike/tests/entity_review/check_faults.py` | 0 | PASS，8 个注入故障均被检出 |
| #15 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/persistence_review` | 0 | PASS，16 例 |
| #15 | `python3 -B -m json.tool contracts/snapshot_manifest.schema.json` | 0 | PASS，清单 Schema JSON 可解析 |
| #16 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/cognition_bridge_review` | 0 | PASS，28 例 |
| #17 | `python3 -B prototypes/phaser-spike/tests/time_review/probe.py` | 0 | PASS，12 例 |
| #18 | `python3 -B prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 0 | PASS，43 组 |
| #18 | `python3 -B prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 0 | PASS，8 组 |
| #18 | `python3 -B prototypes/phaser-spike/tests/map_review/legacy_probe.py` | 0 | PASS，地图历史 27 组 |
| #18 | `python3 -B prototypes/phaser-spike/tests/map_review/verify_docs.py` | 0 | PASS，地图及世界文档检查 |

真实传输、原认知核心接入和目标宿主持久性留后续验收。P1–P6 正式工程验收未批准，均为 **NOT RUN**。

## 文档版本独立复核交接

原独立复核者锁定 #18 新 head，以表中 #18 输入为直接父提交做只读差异复核。确认增量限于审查报告、证据摘要和接口候选状态索引，历史节点仍在，负责人确认范围与独立 PASS 的来源分开记录。逐一校验九个固定 head、main 及冻结文件和 Schema，确认本次没有改动接口语义、正式代码或探针。将文档复核结论与此前设计复验分别记录。
