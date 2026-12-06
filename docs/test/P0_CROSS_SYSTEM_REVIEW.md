# Autolife 九系统 P0 联合设计审查

2026-12-06。范围为唯一仓库 EugeneGao-nju/Autolife--game_version。main 与所要求场景冻结基准均为 `9d32e570955683b0b987d99d79813e05c1e1ea82`。以 GitHub PR 元数据和远端 refs 交叉校验，#9–17 均为本仓、目标 main、开放草案。按 SHA 建立独立工作树，所有变更路径原先都只由相应草案添加。九个候选提交各只有一份契约/接口文档发生变化；联合探针独立保存，模块原探针保留。提交使用普通前进推送。

冻结依据包括 [AGENTS.md](../../AGENTS.md)、[世界 W-001–044](../design/WORLD_ARCHITECTURE.md)、[地图规范](../design/MAP_SYSTEM.md)、[地图命令](../design/MAP_COMMAND_CONTRACT.md)、[地图数据](../design/MAP_DATA_CONTRACT.md)、[场景规范](../design/SCENE_SYSTEM.md)、[场景命令](../design/SCENE_COMMAND_CONTRACT.md)、[场景数据](../design/SCENE_DATA_CONTRACT.md)、[场景 D09–D14、X1、R06/R07/R10/R14](../design/SCENE_REVIEW_RESOLUTION.md)和[冻结报告](../releases/SCENE_SYSTEM_V1.0.0_FREEZE.md)。

## 设计结论及锁定证据

PASS 表示此轮审查范围内设计对齐。CONDITIONAL 表示设计选定失败关闭条件，相关依赖的签收和可实现性仍需独立确认。此轮发现没有要求改动冻结行为，未发现新的冻结设计阻塞。#9 的 RR-01 沿用题述的原 SHA 独立 PASS。锁定分支中的修订报告保留了较早的待复验状态，PR 正文亦不是当前证据。本轮只回归原 RR-01 探针，把新增授权门留给下一次复验。

| PR / 系统 | 结论 | 旧 SHA / 原文件 | 新 SHA / 修订文件 |
|---|---|---|---|
| [#9](https://github.com/EugeneGao-nju/Autolife--game_version/pull/9) 法则 | PASS | [`b8cbdc4593f43f65456f7d1d9fe5760ab9395a98`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/b8cbdc4593f43f65456f7d1d9fe5760ab9395a98/docs/design/WORLD_RULES_COMMAND_CONTRACT.md) | [`27bfb56fce4b166476b6d9c0fa3fbfeab0c6247d`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/27bfb56fce4b166476b6d9c0fa3fbfeab0c6247d/docs/design/WORLD_RULES_COMMAND_CONTRACT.md) |
| [#10](https://github.com/EugeneGao-nju/Autolife--game_version/pull/10) 社会 | PASS | [`7e9f1c295f141815b09fe0a836e60ee6c31b03a2`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/7e9f1c295f141815b09fe0a836e60ee6c31b03a2/docs/design/SOCIETY_INTERFACE_REQUIREMENTS.md) | [`b77058240f6439bb04c5073401e9cb1ea66cc40c`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/b77058240f6439bb04c5073401e9cb1ea66cc40c/docs/design/SOCIETY_INTERFACE_REQUIREMENTS.md) |
| [#11](https://github.com/EugeneGao-nju/Autolife--game_version/pull/11) 建设 | PASS | [`308d5c6950832e0f90ba7849de7f1a4dc1296afa`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/308d5c6950832e0f90ba7849de7f1a4dc1296afa/docs/design/CONSTRUCTION_INTERFACE_REGISTER.md) | [`bbf5a2b07d552cd2f0a9ef6fd6bf931959c9db53`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/bbf5a2b07d552cd2f0a9ef6fd6bf931959c9db53/docs/design/CONSTRUCTION_INTERFACE_REGISTER.md) |
| [#12](https://github.com/EugeneGao-nju/Autolife--game_version/pull/12) 感知 | CONDITIONAL | [`2f97adfe1ec656b188af654c76550d682eb6d0fa`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/2f97adfe1ec656b188af654c76550d682eb6d0fa/docs/design/PERCEPTION_INTERFACE_REGISTER.md) | [`3657b1b265ae5384a885f056147adbc915e3b6ad`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/3657b1b265ae5384a885f056147adbc915e3b6ad/docs/design/PERCEPTION_INTERFACE_REGISTER.md) |
| [#13](https://github.com/EugeneGao-nju/Autolife--game_version/pull/13) 行动 | PASS | [`843c79ea400768a9557f4072bb43195052c76497`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/843c79ea400768a9557f4072bb43195052c76497/docs/design/ACTION_INTERFACE_REGISTER.md) | [`727e6a6074d9efc9820de18f0718790a00416e9b`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/727e6a6074d9efc9820de18f0718790a00416e9b/docs/design/ACTION_INTERFACE_REGISTER.md) |
| [#14](https://github.com/EugeneGao-nju/Autolife--game_version/pull/14) 实体 | PASS | [`8faa8b3040c43c58fe3147eaf9bfc2400431f9f0`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/8faa8b3040c43c58fe3147eaf9bfc2400431f9f0/docs/design/ENTITY_COMMAND_CONTRACT.md) | [`757519882f07f6c68e4048b0aaa77b089bbb1b3a`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/757519882f07f6c68e4048b0aaa77b089bbb1b3a/docs/design/ENTITY_COMMAND_CONTRACT.md) |
| [#15](https://github.com/EugeneGao-nju/Autolife--game_version/pull/15) 持久 | CONDITIONAL | [`1d79d3f5d578b711e7996d5dcffd6001feecc403`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/1d79d3f5d578b711e7996d5dcffd6001feecc403/docs/design/PERSISTENCE_COMMAND_CONTRACT.md) | [`b7f62f8aaf78e6677c9e052640426f04e7279ce8`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/b7f62f8aaf78e6677c9e052640426f04e7279ce8/docs/design/PERSISTENCE_COMMAND_CONTRACT.md) |
| [#16](https://github.com/EugeneGao-nju/Autolife--game_version/pull/16) 认知 | CONDITIONAL | [`87d8fec217c4556193549117ea394a9ccd6c9fb9`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/87d8fec217c4556193549117ea394a9ccd6c9fb9/docs/design/COGNITION_BRIDGE_CONTRACT.md) | [`720024cd49075ab2f97d4cc63054914669700944`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/720024cd49075ab2f97d4cc63054914669700944/docs/design/COGNITION_BRIDGE_CONTRACT.md) |
| [#17](https://github.com/EugeneGao-nju/Autolife--game_version/pull/17) 时间 | PASS | [`4c162245afa944f2aa6e886d2a55a969c267c92f`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/4c162245afa944f2aa6e886d2a55a969c267c92f/docs/design/TIME_INTERFACES.md) | [`e1b5310ca60407055d282614d2abc114b695c393`](https://github.com/EugeneGao-nju/Autolife--game_version/blob/e1b5310ca60407055d282614d2abc114b695c393/docs/design/TIME_INTERFACES.md) |

### 从原候选到联合修订

| 性质 | 差异、最小处置及待审 |
|---|---|
| 实质接口缺口 A | #9 原 §3/§10.4–10.5 已解决独立保障和激活拒绝。#13 ACTION 接口对计划激活缺对称约定；#17 TIME 接口未把批准撤销、激活拒绝的同刻次序写成对应交接。两侧补齐；复验需确认内部类编码保持 D13 的冻结顺序、类内稳定次序和封口。 |
| 实质接口缺口 B | #15 系统 §3 有逻辑排序门；#16 契约的发送前与提交前检查本身留有竞态；#12 PI-08 和 #9 WR-I06/07/10/11 未绑定到同一排序门。采用 #15 短作用域门，最后释放/提交线性化，未知效果先核对。P2/P3 验证跨进程和进程死亡后围栏；P4 验证文件发布。 |
| 实质接口缺口 D | #10 SOC-I02/04/08、#11 CI-01/03/04/06 和 #14 E-I01/03/09/10 各有域责任，但工程、社会许可及物理写入易读成可独立落地。各自增加共同写边界和回滚规则；施工当普通写，现有保障不抢占。P5 验证工程执行与社会违规入口。 |
| 术语及作用域 | WORLD_RULES/RULES、SOCIETY/SOCIAL、COGNITION/BRIDGE 是交接别名。身份、身体、实际收件人分开；内部授权结论、角色已交付事实、应用当前投影分开。 |
| 参数兼容 C | #13 A-P02 的 24h 重试与至少 7d 完整终态是两个约束。#15 的 30 真实日是兼容默认。#13/15/17 补齐裁剪语义；公共诊断的线协议交 ADR-006，保留量交 M08 容量验收。 |
| 工程条件 | 3× 默认倍率、出入口容量配置、免费供应商、快照等待与留存均按原门配置/验证。共同授权门的具体锁与崩溃围栏、旧核心真实版本/文件系统持久性、正式 P5 全量匹配与公平性均为阶段条件。 |

### 各原设计的版本及验收面

| 系统 | 原规范、操作/登记与原验收 | 复验着重 |
|---|---|---|
| RULES | WORLD_RULES v0.2.0、命令 §2–6 WR-I01–11、WORLD_RULES_ACCEPTANCE 与 RR-01 修订报告 §7 | 准入、批量治理、激活/撤销、过滤和审计。子级规则不能补授批准。 |
| SOCIETY | SOCIETY_SYSTEM、SOC-D01–25、SOC-I01–11、SOCIETY_ACCEPTANCE T01–36 | 创建升级、组织治理、协作/分享、冻结；维持免费路由和独立预算。 |
| CONSTRUCTION | CONSTRUCTION_SYSTEM v0.1.0、CI-01–10、CONSTRUCTION_ACCEPTANCE CA-01–11 | 提案、占地、物料/施工阶段、取消与确权、归档及工程恢复。 |
| PERCEPTION | PERCEPTION_SYSTEM、PI-01–11、PERCEPTION_ACCEPTANCE | 被动及主动观察、已知图、授权公开投影、回执/资源缓存和失察。 |
| ACTION | ACTION v0.1.0-proposed、命令操作矩阵及接口登记、ACTION_ACCEPTANCE | 信封规范化、阶段重验、路径/结算、取消、未知状态和可见回执。 |
| ENTITY | ENTITY_SYSTEM、命令能力组、E-I01–10、ENTITY_ACCEPTANCE | 生灭冻融、授权换身、跨域移动、闭包迁移、认知映射与历史。 |
| PERSISTENCE | PERSISTENCE v1.0.0-rc.1、命令操作和 PS-I01–12、PERSISTENCE_ACCEPTANCE | 联合快照/验证、预览及切换、局部/完整/分支恢复、保留与未知费用。 |
| COGNITION | COGNITION_BRIDGE v1.0.0-rc.1、逻辑操作与 CB-X01–12、COGNITION_BRIDGE_ACCEPTANCE | 核验原阶段、提案/结果、真实材料、授权经验、原人格闸门及读面。 |
| TIME | TIME v0.1.0-proposed、pause/resume/set_rate/snapshot、TIME_INTERFACES、TIME_ACCEPTANCE | 停机/暂停、封口、倍率锚点、有效事件、X1、三时钟及恢复。 |

详细交接的输入、输出、合法前后态及反例见[联合对照](../design/P0_CROSS_SYSTEM_INTERFACES.md)。

## 实际离线验证

Python 3.12.14、SQLite 3.53.1、地图跨语言 TypeScript 5.8.3。临时 SQLite 和合成人格文件使用系统临时目录。模块命令从表中对应修订工作树根运行，review 指联合审查树。探针证明有限样例；跨进程锁、真实缓存及应用安全、原人格文件替换和真实账本的端到端验收留后续门。

| 工作树 | 命令 | 退出码 | 实测 |
|---|---|---|---|
| review | `python3 -B prototypes/phaser-spike/tests/cross_system_review/probe.py` | 0 | PASS，5 个 A–D 联合测试。 |
| pr9 | `python3 -B prototypes/phaser-spike/tests/world_rules_review/rr01_probe.py` | 0 | PASS RR-01 lost ACK: reopen finds atomic rejection, receipt, outbox and exact watermark: ((2, 0, 0, 'E'), ('activation', 'activation-cmd', 'rejected-authorization-expired'), ('activation', 'rejected-authorization-expired')) PASS RR-01 rejection replay and later lawful settlement: ('rejected-authorization-expired', True, 'arrived-E', 'applied') PASS RR-01 replay after later events does not duplicate or rewind: ('rejected-authorization-expired', True, (4, 0, 0, 'E'), 4, 4)  |
| pr9 | `python3 -B prototypes/phaser-spike/tests/world_rules_review/revision_probe.py` | 0 | PASS M06 resumed effective boundary: ('ruptured', 'E1') PASS N01 WR-T31/32 provisioned needs and cognitive schedule: (True, ('ORIENT', 'PLAN', 'BROWSE', 'APPRAISE', 'CONSOLIDATE', 'WRITE'), False, False) PASS revision reference assertions (finite synthetic semantics)  |
| pr10 | `python3 -B prototypes/phaser-spike/tests/society_review/society_reference_assertions.py` | 0 | Ran 36 tests in 0.028s  OK  |
| pr11 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/construction_review` | 0 | Ran 14 tests in 0.480s  OK  |
| pr12 | `python3 -B -m unittest discover -s docs/test/perception_reference` | 0 | Ran 66 tests in 0.005s  OK  |
| pr13 | `python3 -B -m unittest discover -s tests/fixtures/action_p0` | 0 | Ran 54 tests in 0.050s  OK  |
| pr14 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/entity_review` | 0 | Ran 48 tests in 0.005s  OK  |
| pr14 | `python3 -B prototypes/phaser-spike/tests/entity_review/check_faults.py` | 0 | DETECTED generation: test_E08_01_old_generation_checked_before_replay DETECTED cascade: test_E07_03_delete_has_no_cognitive_cascade 8 injected faults detected  |
| pr15 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/persistence_review` | 0 | Ran 16 tests in 1.247s  OK  |
| pr15 | `python3 -B -m json.tool contracts/snapshot_manifest.schema.json` | 0 |         }     } }  |
| pr16 | `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/cognition_bridge_review` | 0 | Ran 28 tests in 0.151s  OK  |
| pr17 | `python3 -B prototypes/phaser-spike/tests/time_review/probe.py` | 0 | Ran 11 tests in 0.771s  OK  |
| review | `python3 -B prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 0 | D PASS existing G-S and M07-M10 gate lines unchanged D PASS conflicting old rules removed from active documents; all three state actual-recipient key PASS rc.4 reference assertions {'A': 15, 'B': 8, 'C': 16, 'D': 4} 43  |
| review | `python3 -B prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 0 | PASS X3 timed passage: ['ordinary'] PASS X3 timed teleport: ['magic'] PASS 8 independent rc.4 extension assertions  |
| review | `python3 -B prototypes/phaser-spike/tests/map_review/legacy_probe.py` | 0 | PASS 27 upstream TMX decoded 625 ground cells; nonzero tileset offset requires handling or rejection upstream normalized ground SHA256 d2f61db3da94c37b02e2c7d6f2f8d5b1c9b20d1be98b48ae01c06e14b9714d29 Total: 27 assertion groups passed  |
| review | `python3 -B prototypes/phaser-spike/tests/map_review/verify_docs.py` | 0 | PASS 20 map decisions, 44 world decisions, retained rc.2 report, 33 matrix rows, M01–M13, archive paths  |
| review | `npm exec --yes --cache prototypes/phaser-spike/.work/cross-system-review/npm --package=typescript@5.8.3 -- tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/cross-system-review/ts` | 0 | PASS，编译。 |
| review | `node prototypes/phaser-spike/.work/cross-system-review/ts/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json > prototypes/phaser-spike/.work/cross-system-review/vectors.json` | 0 | PASS，Node v24.22.3 生成向量。 |
| review | `python3 -B prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/cross-system-review/vectors.json` | 0 | PASS，34 组，含跨语言向量。 |
| review | `python3 -B -m pytest -q -p no:cacheprovider --basetemp=prototypes/phaser-spike/.work/cross-system-review/pytest prototypes/phaser-spike/tests/test_acceptance.py prototypes/phaser-spike/tests/test_scheduler.py prototypes/phaser-spike/tests/test_world.py` | 1 | 默认 Python 无 pytest，转锁定依赖。 |
| 原型根 | `python3 -m venv .work/cross-system-review/venv` | 0 | PASS。 |
| 原型根 | `PIP_CACHE_DIR=.work/cross-system-review/pip .work/cross-system-review/venv/bin/python -m pip install -r server/requirements.lock` | 0 | PASS，pytest 9.0.3 等。 |
| 原型根 | `.work/cross-system-review/venv/bin/python -B -m pytest -q -p no:cacheprovider --basetemp=.work/cross-system-review/pytest tests` | 0 | PASS，原型后端 25 例。 |

未运行的项包括历史 rc.2/rc.3 场景树复现、浏览器/构建、目标宿主和原认知真实接入、现实供应商及账本，以及 P1–P6 正式验收（均 **NOT RUN**）。此次审查不构成冻结批准。

## 下一位独立 Codex 的复验清单

1. 用上表精确 SHA 锁定九个新 head 和 main，核验 GitHub PR 仍为同仓开放草案。比对各单文件联合修订与基准，核实冻结文档和既有 RR-01 修订原文未动。
2. 复跑本页命令。改变同刻接纳序号与稳定 ID，分别以较早到达、休眠唤醒、批准撤销、失效备用资源和提交 ACK 丢失复核 D13/X1。证据使用有效事件前态。
3. 单独复核授权门的实施可行性，模拟两个收件人、撤权前后及未知接收写入、旧回执和公开投影差分。核验人格首次发布与屏障、合成时钟和旧世代前置、真实账本隔离。
4. 将工程占用、材料扣减故障和组织转授放进同一有效时序，再覆核原验收门与本次有条件项。记录精确 SHA、命令、反例、退出码和设计结论。
