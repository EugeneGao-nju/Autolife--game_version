# ACTION_P0_STATUS

版本 v0.1.0-proposed，状态 Proposed。仓库 `EugeneGao-nju/Autolife--game_version`，Codex Cloud 实例 `ccarenv_b64_Y2NhcmVudl8wMjc1NjQ3MTE5OTA4MTkxYmY1YThhMGFlNjAwMWNmZA`。启动时 GitHub 仓库、检出 origin 和远端 main 一致；main 与冻结锚点均为 `9d32e570955683b0b987d99d79813e05c1e1ea82`。从该提交建立 `docs/p0-action-system`。比较基线没有额外并行 ACTION 设计。现行冻结来源与历史审查记录如下。

## 阅读、版本及冻结追踪

除标明历史探针取材外，本表全部路径均读取自上述 main SHA，并以该树做改动范围检查。文件简称保持仓库原名。

| 路径 | 版本与章节 | 约束及候选落点 |
| --- | --- | --- |
| `AGENTS.md`、`docs/REPOSITORY_LAYOUT.md` | 仓库约束全文；布局 0.1.0 全文 | 合成数据、目录、阶段约束；参考断言是夹具，位于授权 `tests/fixtures/action_p0`。 |
| `docs/TECHNICAL_DESIGN.md` | 0.1.0 草案 §§0–17，尤其 §§2–8、11–12 | 认知核心、来源、单库/跨库、接纳与时间；候选不替代 ADR。 |
| `docs/adr/ADR-002-game-framework.md` | P0 引擎决策记录 | 原型隔离；本轮无运行组件。 |
| `docs/design/WORLD_ARCHITECTURE.md` | v1.0 §§1–12，尤其 §§3–8、11 | 有效世界时间、法则、0 及连续性；行动系统和接口登记。 |
| `docs/design/MAP_SYSTEM.md`、`MAP_DATA_CONTRACT.md` | v1.0.0；R-M03/04、数据 §§1–8 | 稳定排序与原子格位、精确数值、L1–L3；A-P01/04/05、AT-A14/17–22。 |
| `docs/design/MAP_COMMAND_CONTRACT.md` | v1.0.0 §§1–4 | 地图信封、原错误码、授权结果、M07–M10 原门；命令契约及接口登记。 |
| `docs/design/SCENE_SYSTEM.md` | v1.0.0 全文及冻结记录 | 位置与场景权威、在途和运行；行动系统场景通行。 |
| `docs/design/SCENE_DATA_CONTRACT.md` | v1.0.0 §§1–7 | 注册表、各域版本、领域权威、精确值与 D14；数据与命令契约。 |
| `docs/design/SCENE_COMMAND_CONTRACT.md` | v1.0.0 §§1–7 | 分域依赖、view_token、通行内部接口；命令与接口登记。 |
| `docs/design/SCENE_DECISIONS.md` | v1.0.0-rc.1 历史登记 S01–S10，由 v1.0.0 主规范纳入 | 180 原始决议；S04 在途、S05 运行、S07 六权、S09 感知和 S10 跨系统。 |
| `docs/design/SCENE_REVIEW_RESOLUTION.md` | v1.0.0；D06、D09–D14、X1、R06/R07/R10 | 破裂、联合退出、应急、批量归档、有效序位及原子写；行动系统追踪至 A28–A51，六元键见数据契约。 |
| `docs/test/MAP_ACCEPTANCE.md`、`SCENE_ACCEPTANCE.md` | 地图 v1.0.0 T01–T39；场景 v1.0.0 §§1–5 | M07–M10、G-S01–08、G-S04A/B、RC3-04/09/10/11。原门生产状态沿用。 |
| `contracts/map.schema.json`、`map_object.schema.json`、`scene.schema.json` | Draft 2020-12；实例版本 2、2、4；全部 definitions/边界按冻结格式 | 不新增 ACTION 持久 Schema。元校验由现有探针执行。 |
| `prototypes/phaser-spike/tests/map_review/` | legacy、rc3、verify_docs、coordinates.ts、vectors.json，冻结树版本 | 地图原有回归、同一组数值与坐标案例。 |
| `prototypes/phaser-spike/tests/scene_review/` | rc2、rc3、rc3_independent、rc4、rc4_independent，冻结树及历史比较 | 历史候选固定 `c8ee03e00cb13f26837b09ad26f96c0f229b132c`；现行基线跑 rc4 两组。 |
| `docs/releases/SCENE_SYSTEM_V1.0.0_FREEZE.md`、`docs/test/SCENE_RC4_INDEPENDENT_REVIEW.md`、`SCENE_RC4_REVISION_REPORT.md`、`MAP_DESIGN_REVIEW_FINAL.md` | 发布基线及复跑命令 | 历史候选与现行套件分别复验；既有业务案例交原阶段。 |

## 实际验证

环境为 Python 3.12.14、SQLite 3.53.1、jsonschema 4.26.0（既有冻结探针），Node v24.22.3、TypeScript 5.8.3（冻结项目指定版本）。新增 ACTION 夹具仅用 Python 标准库。地图历史探针沿用固定 SHA256 的公开 Tiled 示例；取材与依赖准备只用于原有离线本地断言。新增参考断言不访问网络。

| 执行命令（仓库根，除注明） | 退出码及证据 |
| --- | --- |
| `python3 -B -W error tests/fixtures/action_p0/test_reference.py` | 0；54 项通过，52 个 AT 分组、81 个状态对的矩阵检查及接纳/终结依赖复核。 |
| `python3 -B -W error tests/fixtures/action_p0/test_reference.py Acceptance.test_A41_sqlite_each_write_rolls_back Acceptance.test_A42_watermark_cannot_skip_predecessor` | 0；临时磁盘 SQLite，16 类写入逐项中止，独立连接读取前态；提交后重开验证完整后态及重放，后序不得越过回执写失败。 |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py` | 0；27 组，含公开 TMX 的 625 个格位。 |
| `python3 prototypes/phaser-spike/tests/map_review/verify_docs.py` | 0；20 地图、44 世界决策及 33 行 Tiled 矩阵。 |
| `npm exec --yes --package typescript@5.8.3 -- tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/action-p0` | 0；编译坐标探针。 |
| `node prototypes/phaser-spike/.work/action-p0/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json > prototypes/phaser-spike/.work/action-p0/typescript-output.json` | 0；28 轴向、4 镜头向量。 |
| `python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/action-p0/typescript-output.json` | 0；34 组，Python/TypeScript 对照一致。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc2_probe.py` | 0，现行及历史工作树；包含历史候选反例。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_probe.py` | 历史固定工作树 0，61 组；直接对冻结 v4 树执行为 1，首项历史 v3 Schema 断言失败。历史版本配对是冻结报告中的复跑方式。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_independent_probe.py` | 0，历史 25 项，包含有意复现旧缺口；现行树单独运行也为 0。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 0；43 组（15/8/16/4），含阶段门与冻结条款。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 0；8 项冻结扩展断言。 |
| `git diff --cached --check`、`git diff --cached --name-status 9d32e570955683b0b987d99d79813e05c1e1ea82` | 0；变更为 7 份行动文档和 3 份夹具，全部新增，无既有文件变动。 |
| `git diff --cached --exit-code 9d32e570955683b0b987d99d79813e05c1e1ea82 -- contracts` | 0；三份冻结 Schema 完全相同。限定路径、文本文件类型和常见凭据格式扫描通过；生成产物位于已忽略的原型工作区或临时目录。 |

## 仍需复核

- ACTION 命令规范化全部字段、定义版本迁移、24 小时/7 天边界、32 步计划并发、重规划、归档指纹键等有文档及部分参考断言。跨进程幂等、真实回执生存周期和真实数据库行动实现尚未验证。
- A16、A24–26、A34–40、A43–50 与 A52 含领域替身或合成输入。G-S04A/B 的真实响应、缓存、预取、重定向、权限与时间侧信道，D09 长期公平性，真实调度、联合快照与跨库副作用、授权后外部对账均待各域工程验收。
- X1 探针按 16 类写验证原子提交及持久水位，正式跨域表结构、进程崩溃及真实领域调度仍待验证。地图通用原型单元测试不属于冻结参考探针复跑；本轮未运行通用原型工具链、设备或生产验收。
- 候选以冻结场景补充规范及冻结发布记录为现行约束，保留历史登记的原始标题与阶段标签。未发现需修改冻结规范的冲突。负责人正式冻结前需完成 [跨模块复核](../design/ACTION_INTERFACE_REGISTER.md)，确认四项可调默认和 A-P01/P02/P05 的精化。对应生产阶段门均未运行。
