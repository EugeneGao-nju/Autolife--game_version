# DESIGN-REVIEW-MAP-002 地图规范 rc.3 复审

日期：2026-12-05（Asia/Shanghai）。范围：PR #3，基准 d62777d9848e21016b018962849c036fc46a33fb；上位 WORLD_ARCHITECTURE 仍来自 10a7300。复核依据包括 AGENTS.md、总体技术设计、世界架构、原六份 rc.2 规范、[上一轮审查报告](MAP_DESIGN_REVIEW.md)、负责人 R-M01–05 与 Tiled v1.11.2 的版本化参考。原报告保留不变。

**结论：CONDITIONAL PASS。** 五项负责人决策均已转成 rc.3 规范和验收门。可提交负责人评审，**尚未达到正式冻结条件**。完整 Tiled 基线的运行映射和发布门仍有工程与负责人批准依赖。参考实验验证关键规则，未验收正式地图引擎，未授权开始 P1。

## 1. M01–M13 逐项复核

| 原问题 | 状态 | 证据或交接 |
| --- | --- | --- |
| M01 | 已解决并经过验证 | 世界/区域/地点/场景归属一致。创建场景命令使用父 location_id，协议测试保留 W-001 和 D01。 |
| M02 | 已解决并经过验证 | 反解 CSS、镜头、投影，复跑地块共享边、负坐标和 90° 面向；rc.3 跨语言向量通过。 |
| M03 | 规范已解决，等待工程实现验收 | 首期全面兼容 Tiled v1.11.2 的 A/B/C/D 矩阵与诊断写入契约。最小解码和等价转换已验证，真实编辑器/全部对象和运行适配待验。 |
| M04 | 规范已解决，等待工程实现验收 | 多渲染组件、排序依赖和诊断规则明确；单格、矩形、L/U、循环、旋转与隐藏墙参考验证通过。正式 Phaser 资源与实机验收待执行。 |
| M05 | 规范已解决，等待工程实现验收 | 持久接受序号、原子 reserve/arrive/cancel、过期和恢复写入契约；SQLite 参考探针通过，长时公平性与调度参数由行动/时间系统验收。 |
| M06 | 已解决并经过验证 | rc.1 的三个漏检仍由 rc.2 回归拒绝；v2 元规范、合法单图与多组件、越界/版本/缺角负例通过。 |
| M07 | 跨模块移交，已建立明确接口及验收门 | ACTION_SYSTEM/TIME_SYSTEM；空间验证、写入、占用、取消、版本及回执语义，P1 基础/P2 在途恢复为后续门槛。 |
| M08 | 跨模块移交，已建立明确接口及验收门 | PERSISTENCE_SYSTEM；完整实例、版本、事件游标和事务，P2 基础恢复、P4 联合快照、P6 完整恢复/回退。 |
| M09 | 跨模块移交，已建立明确接口及验收门 | SCENE_SYSTEM；稳定 ID、边及原子变更，P2 连接、P3 缺失观察、P5 扩建/删除完整性。 |
| M10 | 跨模块移交，已建立明确接口及验收门 | WORLD_RULES/PERCEPTION_SYSTEM；可信上下文及裁剪结果，P1 基础拒权、P3 信息隔离、P5 共用授权入口。 |
| M11 | 规范已解决，等待工程实现验收 | T35–T39 补多格遮挡、完整矩阵、移动并发、共享坐标与阶段门；与 T01–T34 共存。 |
| M12 | 已解决并经过验证 | 明确 int32、精确十进制校验和 binary64 半开比较。28 轴向及 4 镜头向量 Python/TS 相同，浮点 nextafter 反例消除。实机输入误差独立验收。 |
| M13 | 已解决并经过验证 | 六份归档路径完整、rc.2 原报告保留、新增复审和 Tiled 规范，原 ZIP 未恢复。基准地图 20 项逐条比对，世界架构整个文件字节未变。 |

## 2. 五项决定的落实

- **R-M01 / 遮挡**：MAP_SYSTEM §3.1、DATA §3 及 map_object v2 规定逻辑实体与视觉组件、按角资源、排序锚和遮挡格、显式前置关系以及循环拒绝。参考排序按实际重叠和相对占地建立局部依赖，未直接改 Phaser。
- **R-M02 / Tiled**：基线正式发行版 v1.11.2，覆盖 33 行（A 4、B 20、C 3、D 6）。覆盖含 TMX/TMJ、TSX/TSJ、TX/TJ、正交/等距/交错/六边形、无限块、所有层/对象和编码，以及项目、自定义类型、Wang/地形。D 类保留源并显式解决，不满足约束的输入阻止发布。三角邻接反例表明任意六边形图不存在普适的无损四邻接转换；批准的分场、重设计和绑定是具体地图的适配选择，不能由编译器默默替用户决定。[兼容矩阵、诊断和工程拆分](../design/TILED_COMPATIBILITY.md)
- **R-M03 / 预留**：MAP_SYSTEM §4.1；起点占用保持至到达，目标排他预留，态变化以 SQLite 写事务提交。实际关闭并重开合成 SQLite，恢复探针保留确认格并清除在途预留。取消、到期、同格竞争、交换拒绝、改图及回滚用例通过。
- **R-M04 / 精度**：MAP_SYSTEM §2.1，模板与定义 Schema 采用统一 int32 范围。端点精确比较保留左侧的可表示浮点邻值，同一 binary64 输入跨语言一致；实际屏幕采样误差需要设备夹具。两份 Schema 均升为 2，因为整数范围收紧及多组件新形状属于兼容性变化；不联动修改旧定义/模板发布版本，旧实例须按显式迁移和验证处理。
- **R-M05 / 移交**：命令契约 §4 列责任方、地图接口、未定协议、完成阶段、验收条件和禁止进入的阶段。统一行动、权限、感知、生命周期及联合存档仍归相应模块。[跨模块阶段门](../design/MAP_COMMAND_CONTRACT.md#4-r-m05-跨模块接口与验收门)

完整 Tiled 范围会增加 P1 的多格式/依赖解析、中间模型、语义适配、限额和路径沙箱、确定性编译及独立 fixture 矩阵。Phaser 可复用显示、部分 JSON 装载，libtiled 及 Python 标准库可评估格式与解码复用；选型仍需版本与许可证/维护评估。尤其需要确认 B 类扩展视觉产物合约、Zstandard 依赖和 D 类适配审核流程，并确认完整矩阵对正式场景制作的里程碑影响。未降低全面兼容目标，也未改变上位开发阶段。

## 3. 可复现验证与退出状态

验证在 Linux 上执行，Python 3.12.14、jsonschema 4.26.0、SQLite 3.53.1、Node 24.22.3、TypeScript 5.8.3。命令从仓库根执行，pytest 行另注明目录。

| 命令 | 状态与观测 |
| --- | --- |
| `git fetch origin refs/heads/docs/map-system-v1:refs/remotes/origin/docs/map-system-v1 refs/heads/main:refs/remotes/origin/main`、`git diff --name-status HEAD..origin/docs/map-system-v1` | 0；本地与远端同为 d62777d，无他人改动。 |
| `gh api repos/mapeditor/tiled/releases/tags/v1.11.2 --jq '[.tag_name,.draft,.prerelease,.html_url]'`；下载同 tag 下 docs/reference 的 tmx-map-format、json-map-format、global-tile-ids 以及 COPYING | 0；正式 release，官方格式字段和许可证逐项核对。 |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py` | 0；27 组原实验全过。适配了旧脚本取材路径，从 Git 历史读取和校验原 ZIP 及 rc.2 Schema，上游真实 TMX 通过校验值固定。 |
| `prototypes/phaser-spike/client/node_modules/.bin/tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/map-review-002` | 0，编译 TypeScript 参考探针。 |
| `node prototypes/phaser-spike/.work/map-review-002/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json > prototypes/phaser-spike/.work/map-review-002/typescript-output.json` | 0；通过 28 轴向和 4 镜头向量，含负零、整数边界、紧邻可表示数和负扩建选区。 |
| `python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/map-review-002/typescript-output.json` | 0；34 组 rc.3 断言通过，包括跨语言比对、排序、真实重开合成数据库、Draft 2020-12、Tiled 关键格式与弯折拓扑反例。 |
| 从原型根 `.venv/bin/python -m pytest -q tests --basetemp=.work/map-review-002-pytest` | 0；25 passed in 0.98s，既有原型回归。 |
| `python3 prototypes/phaser-spike/tests/map_review/verify_docs.py`、`git diff --check` | 0；20/44 项决策、13 个问题状态、矩阵计数、归档路径和原报告保留验证。 |

最小 Tiled 测试覆盖等价 TMX/TMJ、小端 uint32、Base64、gzip/zlib、标志拆分与负 chunk。旧探针重新执行了上游 TMX 625 格地层解码和确定性编译向量。rc.3 实测看到六边形三角邻接与目标四邻接的数量不同。未测试 Zstandard 真正解码、全部方向及对象组合、外部集/模板全链路、项目导出、真实 Tiled GUI 往返、正式编译的字节稳定或沙箱压力。未执行生产迁移、联合恢复、实际设备点选或 Phaser 正式遮挡验收。

新增的脚本和共享合成向量位于允许的 P0 测试目录，产物位于原型 .work，均不进入正式引擎。原型源代码、main、既有世界决策、真实数据库、私有存档和真实 DeepSeek API 均不受本轮影响。
