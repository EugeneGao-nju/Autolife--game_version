# Autolife P0 结项批准记录

**P0-07 负责人已批准 · 待生效。** 北京时间 2026-12-06，负责人批准按 #19 已审阅的 P0 技术设计及 ADR-001–008 决定结项。批准的首期为 S001 起居书房与 S002 走廊，采用 Phaser Web，以实测 2 vCPU / 8 GiB Chromium 为本轮参考。4 GiB 硬上限、Android 实机、正式部署及目标设备发布验收留后续阶段。

**生效条件。** 本记录经固定最终 SHA 的只读独立核对与同 SHA CI 通过、由负责人合入主线时生效。当前 #19 为草案，本记录尚未生效。P0 结项与 P1 启动分别授权，P1 未启动，P1–P6 正式验收 **NOT RUN**。

本次批准以结项草案的独立整合复核、九系统与 A1/B1/C1 独立通过、P0-01 的 96 文件内容指纹与 43/43 合成测试，以及两种 Web 视口共六轮通过为依据。批准前最新证据 head 为 `2f8f78e63b59652134f456c531dddb481d768ff2`。 [独立整合证据](../test/P0_CROSS_SYSTEM_INDEPENDENT_REREVIEW_SUMMARY.md) · [P0-01 审计](../test/P0-01-ORIGINAL-CORE-AUDIT.md) · [Web 补测](../test/P0_WEB_REFERENCE_BENCHMARK.md) · [ADR 接受范围](../adr/P0_CLOSEOUT_DECISIONS.md)

状态沿革保留在 #19 的提交历史中。初次整合待补 P0-01，随后补齐 Web 参考及原核心审计证据，最后记录本次 P0-07 批准。

## 固定基线与首期范围

- main 和场景冻结基线为 [`9d32e570955683b0b987d99d79813e05c1e1ea82`](https://github.com/EugeneGao-nju/Autolife--game_version/commit/9d32e570955683b0b987d99d79813e05c1e1ea82)。世界 W-001–044 `10a73003003fd4f73e1268838d83206f97c5ee3b`、地图 v1.0.0 `28d3c994b3cf887c92788f129fbf8b273f686000`、场景 v1.0.0 在各自批准范围内继续有效。冻结正文、逻辑契约和原地图/场景 Schema 均保留。 [世界规范](../design/WORLD_ARCHITECTURE.md) · [地图规范](../design/MAP_SYSTEM.md) · [场景冻结记录](SCENE_SYSTEM_V1.0.0_FREEZE.md)
- [TDD §4、§11–15](../TECHNICAL_DESIGN.md)来自 `64bf20c2f1c293db3b56cfccb9b81408a9016d44`。批准的首期仅 S001 起居书房与 S002 走廊，等距 2D，键鼠与模拟触摸，移动、碰撞、物件与通道、合成认知事件的书目/阅读/休眠映射。家具和美术细节留正式阶段；多主网络、开放世界和动态建设首期不实施。 [原型报告](../test/P0-02-PHASER-SPIKE-REPORT.md)
- Phaser Web 及两种 Chromium 视口为已批准的 P0 参考配置。工具链 Node 24、Python 3.12、Phaser 3.90、Vite 7.3.8、Playwright 1.58.2，Python/JS 均使用仓库锁。P0 测试的模型和远程备份费用预算为零；真实预算由负责人单独审批，保留既有量控及独立账本。 [ADR-001–008](../adr/P0_CLOSEOUT_DECISIONS.md)

## TDD 工作包与质量门

| 工作包 | 本候选证据 | 结论与责任 |
|---|---|---|
| P0-01 原认知与游戏仓库只读审计 | 已核证游戏仓库版本、主线历史、原型入口与锁。负责人授权的 Windows 审计补充了原 Autolife 0.1.0 的白名单内容快照、入口、依赖、许可与静态 SQLite schema，指定隔离测试 43/43 通过。 | **P0 证据已补齐，纳入结项批准**。源码访问阻塞解除。原核心保持私有，部署时区依赖及真实兼容迁移留 P3。 [脱敏证据](../test/P0-01-ORIGINAL-CORE-AUDIT.md) |
| P0-02 客户端原型 | 初版 `64f5ef3cbdef66ec987731e1bb52249fcdce88c9`；修复 `107b81e821e44d40837149266fd3e06a1302cd2b`；合入 `333659bf609d7e7ee39e8a90e59094b229f41c3b`。本候选重跑锁定安装、两种地图加载、遮挡、移动、双向通行、本地 API、触摸、持久恢复、构建和浏览器负例。负责人已在 Codex 桌面试玩。 | **两场景 Phaser Web 合成实测通过，ADR-002 已接受**。最低参考配置的可重复证据见 [Web 补测](../test/P0_WEB_REFERENCE_BENCHMARK.md)。Godot 保留为文档对照，未构建。 |
| P0-03 运行宿主边界 | P0-02 原型报告及本候选浏览器验证，关闭浏览器仍 tick；API 退出/重新启动、低 revision 恢复、世代隔离。按世界 §8，Cloud 提供开发与验证，正式宿主后续批准。 | **P0 边界已验证**。Runtime 在 P2 核验写入、停止及恢复，P6 验已批准正式宿主的重启、24h 和排他。 |
| P0-04 接口、来源与时间 | 冻结命令及 Schema，九稿、#18 和 A1/B1/C1 独立 PASS。重跑 TIME、联合和场景探针，TIME-ORDER/2 与六维交付证据分离，X1 结果可重放。 | **P0 设计证据齐备，ADR-006/007 已接受**。应用、TIME、ACTION 和桥按 P2/P3 执行 G-S03、G-S04A/B 和原周期验收。 |
| P0-05 存档、恢复及容量设计 | [持久化候选](../design/PERSISTENCE_SYSTEM.md)、[Manifest Schema](../../contracts/snapshot_manifest.schema.json)及 16 例参考回归，包含一致性、故障、分支。ADR-005 记录权威选择、保留、计量与回退。 | **P0 设计及合成验证齐备，ADR-005 已接受**。负责人选择权威旧数据与授权私备份，P4 验联合检查点，P6 实测远端备份和恢复。 |
| P0-06 平台、资产、CI 与性能 | 现有原型 workflow 不变。自制占位瓦片及手工地图，Tiled/JSON 布局一致性、锁依赖构建、[最低参考 Web 补测](../test/P0_WEB_REFERENCE_BENCHMARK.md)。 | **2 vCPU / 8 GiB Chromium 实测通过，ADR-008 已接受**。负责人采用此配置作为 P0 参考。4 GiB、Android 实机、正式部署及发布设备矩阵留后续验收。 |
| P0-07 负责人评审与阶段退出 | 北京时间 2026-12-06，负责人明确批准 #19 所载 P0 技术设计、ADR-001–008 与完整首期范围。 [九系统审查](../test/P0_CROSS_SYSTEM_REVIEW.md) · [ADR 决策索引](../adr/P0_CLOSEOUT_DECISIONS.md) | **决策已闭环，结项待生效**。原独立复核者只读核对固定最终 SHA、同 SHA CI 通过后，由负责人合入主线。P1 须另行授权。 |

TDD §11 的原型、接口、离线复现和可逆工具链/零真实调用预算已有实证。负责人批准已齐备，退出以文件顶部的生效条件为准。TDD §12 的 AT-01–08 是全程追踪，当前仅承认有证据的合成用例；正式质量门依各阶段执行。

## 九稿和独立证据

最初整合提交导入锁定 SHA 相对 main 的净文件增量，直接以 main 为父。后续证据和批准记录在同一草案追加。源 PR 状态与历史保留。ACTION 和 PERCEPTION 可执行合成夹具归入原型测试目录。几个探针使用唯一模块名，使原 workflow 的 pytest 能共同收集，断言保持。旧命令见原固定证据，当前入口见本候选验证。两处内部环境标识已从候选树移除。涉及已移除私人入口的旧 SHA 仅作文本，证据指向干净探针 blob。

| 来源 | 固定 head |
|---|---|
| [#9](https://github.com/EugeneGao-nju/Autolife--game_version/pull/9) 法则 | `da539708f70ddb79f05354b190f891fc925b1ce5` |
| [#10](https://github.com/EugeneGao-nju/Autolife--game_version/pull/10) 社会 | `b77058240f6439bb04c5073401e9cb1ea66cc40c` |
| [#11](https://github.com/EugeneGao-nju/Autolife--game_version/pull/11) 建设 | `bbf5a2b07d552cd2f0a9ef6fd6bf931959c9db53` |
| [#12](https://github.com/EugeneGao-nju/Autolife--game_version/pull/12) 感知 | `9672116e6b935c1b842d08a7ebcae2d46667bfeb` |
| [#13](https://github.com/EugeneGao-nju/Autolife--game_version/pull/13) 行动 | `95d479a986e64d9006455d681c53915f7e8c2851` |
| [#14](https://github.com/EugeneGao-nju/Autolife--game_version/pull/14) 实体 | `757519882f07f6c68e4048b0aaa77b089bbb1b3a` |
| [#15](https://github.com/EugeneGao-nju/Autolife--game_version/pull/15) 持久 | `183420802d4c81fb54c29c7d86438b56d85f2183` |
| [#16](https://github.com/EugeneGao-nju/Autolife--game_version/pull/16) 认知 | `d5ce5624af26a0d06400602656b97caba7f2b149` |
| [#17](https://github.com/EugeneGao-nju/Autolife--game_version/pull/17) 时间 | `79d373f750a677e90b2235e60dbe4bc9e0387e77` |
| [#18](https://github.com/EugeneGao-nju/Autolife--game_version/pull/18) 联合审查 | `6974a45cd59a13a5d9852cecc76b43775805556b` |

此前由与设计作者分离的 Codex 只读复验，A1 TIME-ORDER/2、B1 DELIVERY-FENCE/1、C1 PERSONA-COMPLETE/1 均 PASS。#10/#11/#14 沿用原独立检查的 PASS；RR-01 四元键仅作为历史回归。本候选的独立复核待运行。 [独立复验证据](../test/P0_CROSS_SYSTEM_INDEPENDENT_REREVIEW_SUMMARY.md)

[原 #18 workflow 47614313185](https://github.com/EugeneGao-nju/Autolife--game_version/actions/runs/47614313185) 对应同一 `6974a45cd59a13a5d9852cecc76b43775805556b`。第 1 次在 Browser integration 步骤失败（触摸超时），第 2 次全绿。此次原型合成回归另记；新候选 CI 以 PR 所示实际 head 为准。

## 本候选实际验证

实测环境为 Linux、Node 24.22.3、Python 3.12.14、SQLite 3.53.1、Chromium 156.0.8078.79。只使用回环服务与合成数据库。表内命令从仓库根执行，注明“原型根”的从 prototypes/phaser-spike 执行。浏览器测试设置 SPIKE_CHROMIUM 为本机 Chromium 可执行文件。

| 范围 | 命令 | 退出码及证据 |
|---|---|---|
| 锁定安装，原型根 | `python3 -m venv .venv`，`PIP_CACHE_DIR="$PWD/.work/pip" .venv/bin/python -m pip install -r server/requirements.lock`，`npm --prefix client --cache "$PWD/.work/npm" ci` | 0 / 0 / 0 |
| 整合默认收集，原型根 | `.venv/bin/python -B -m pytest -q -p no:cacheprovider tests --basetemp=.work/pytest` | 0，251 例、203 子例。包括原 25 项后端测试及 ACTION、PERCEPTION、ENTITY、CONSTRUCTION、PERSISTENCE、COGNITION 合成断言。 |
| Web 构建，原型根 | `npm --prefix client run build` | 0，类型检查 + Vite 产物；JS 包有历史大 chunk 警告。 |
| 浏览器正/负例，原型根 | `SPIKE_CHROMIUM=/usr/bin/chromium npm --prefix client test`，`SPIKE_CHROMIUM=/usr/bin/chromium node tests/browser-negative.mjs` | 0 / 0，遮挡、地图、触摸、认知合成事件、重启/重连/低 revision 恢复；4 项负例确认内层故障均退出 1。 |
| 历史初始性能，原型根（原 #19 起点） | `SPIKE_CHROMIUM=/usr/bin/chromium node tests/closeout-benchmark.mjs` | 0，1000×800，3 秒浏览器帧回调 57.0 FPS，20 次热切场点击至位置 UI 更新 p95 93.5ms。Cloud 单次样本，以 TDD 的 30 FPS/1s 为对照。帧回调是浏览器节奏代理，未测低端设备 GPU 渲染和长时间稳定性。 |
| 最低参考 Web 补测，原型根 | `taskset -c 0,1 env SPIKE_CHROMIUM=/usr/bin/chromium node tests/closeout-benchmark.mjs` | 0，桌面及模拟触摸各 3 轮，每轮两场景各 10 秒、20 次暖切场。硬上限、实际结果及与旧样本差异见 [补测报告](../test/P0_WEB_REFERENCE_BENCHMARK.md)。 |
| 联合及时间 | `python3 -B prototypes/phaser-spike/tests/cross_system_review/probe.py`，`python3 -B prototypes/phaser-spike/tests/time_review/probe.py` | 0 / 0，8 + 12 项。 |
| 场景 | `python3 -B prototypes/phaser-spike/tests/scene_review/rc4_probe.py`，`python3 -B prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 0 / 0，43 + 8 组。 |
| 地图历史及冻结索引 | `python3 -B prototypes/phaser-spike/tests/map_review/legacy_probe.py`，`python3 -B prototypes/phaser-spike/tests/map_review/verify_docs.py` | 0 / 0，27 组及冻结编号/归档路径。 |
| 地图跨语言 | `prototypes/phaser-spike/client/node_modules/.bin/tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/map-ts`，`node prototypes/phaser-spike/.work/map-ts/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json > prototypes/phaser-spike/.work/map-vectors.json`，`python3 -B prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/map-vectors.json` | 0 / 0 / 0，34 组，含 TS/Python 交叉向量。 |
| 其余独立回归 | `python3 -B prototypes/phaser-spike/tests/world_rules_review/rr01_probe.py`，`python3 -B prototypes/phaser-spike/tests/world_rules_review/revision_probe.py`，`python3 -B prototypes/phaser-spike/tests/society_review/society_reference_assertions.py`，`python3 -B prototypes/phaser-spike/tests/entity_review/check_faults.py` | 全部 0，RR-01 历史通过，法则参考通过，社会 36 例，实体 8 个故障均检出。 |
| Schema、差异与链接 | `python3 -m json.tool contracts/snapshot_manifest.schema.json`，`git diff --cached --check`，固定基线冻结路径净差异、Markdown 本地文件目标和导入文本隐私扫描 | 通过；移动夹具后的首次链接检查退出 1，修复 ACTION 说明相对链接后复查退出 0。冻结路径零差异。 |

## 后续门、风险与回退

- 正式场景/规则交付保持 G-S01–08、M07–10 与 [冻结报告实施门](SCENE_SYSTEM_V1.0.0_FREEZE.md#后续实施任务)。应用在 P2 验实际授权视图、受控响应与旧世代；P3 验实际逐收件者交付、隔断及旧核心，P4 验真实文件边界与联合人格快照，P6 验恢复、平台、私备份和容灾。
- 原核心内容快照已定位。维持合成路径，P3 前固定部署的 IANA 时区数据或依赖并验证原入口、正式授权、生产 schema 和迁移。原核心公开复制须另获许可。正式宿主留 P6，4 GiB 硬上限与 Android 发布设备验收仍未完成。
- 原 #18 触摸超时提示有波动风险，独立复核者应保留首败记录并核对本 SHA CI，而非覆盖历史。合成性能是同机基线，生产帧率目标按目标设备重复采样。
- 合并前发现失败，保留 main 与十个来源 PR 并修改或放弃候选。若以后已合并但须回退，由负责人评估依赖后撤回原子结项提交；本 PR 无生产迁移、真实状态或备份副作用。移除候选会恢复原阶段指针，已冻结设计继续有效。
