# WORLD_RULES v0.2.0 · P0 独立复审

2026-12-05（Europe/Berlin）

## 结论

**CONDITIONAL PASS。** v0.2.0 已为原 FAIL 的主要问题建立可判定的设计契约。复审保留一项冻结前条件 **RR-01**，涉及未来规则激活依赖可能失效的批准时，能否把它作为场景既有承诺的可用条件。当前正文的保护不变量足以要求失败关闭，仍需明确准入判据及条件性排期失败的终态。不能将有条件的复审结论作为负责人批准或工程通过。

本报告的“设计闭合”指固定文档给出足够的行为边界，原反例已有明确的阻断条件。正式 WR-J1–J7 和冻结地图、场景工程阶段门仍全部 **NOT RUN**。既有离线原型测试作为回归证据单列。

## 固定范围

| 对象 | 已核对值 |
| --- | --- |
| 云环境和仓库 | 原 Autolife--game_version 云实例 `ccarenv_b64_Y2NhcmVudl82OWE1ZDRjN2I5NzA4MTkxOGIyZDJmMGU0MDkyZmI1Mg`，Cloud 配置与上轮一致，origin 为 `EugeneGao-nju/Autolife--game_version`。原工作树 `work` 保持干净。 |
| Draft PR #9 | open，head `6d6f3f0f01945df8bce48280de8ea999b879ca2b`，设计分支 `docs/p0-world-rules`，API、PR ref 和远端分支一致。 |
| Base 和 merge-base | `9d32e570955683b0b987d99d79813e05c1e1ea82`，main 冻结场景基线。 |
| 原 FAIL | `622a3e2200a8fb2cbbf4031c8a9386cc205ae543`，其父和旧审查对象为 `cf47f4c55a19dac273202cb69fd46e74f272abe8`。从原审查工作树运行原探针。 |
| 差异 | 新 head 相对基线只增四份设计/决策文档、三份验收/修订/追踪文档及 revision_probe.py。总体、地图、场景、Schema 及验收冻结文件无变化。D01–D05 在 WR §0.1 和 DEC §1 与原候选逐行一致。 |
| 相邻候选 | 读取接口登记：SOCIETY #10 `7e9f1c295f141815b09fe0a836e60ee6c31b03a2`（SOC-I04/I08）、CONSTRUCTION #11 `308d5c6950832e0f90ba7849de7f1a4dc1296afa`（CI-05/06/10）、PERCEPTION #12 `2f97adfe1ec656b188af654c76550d682eb6d0fa`（PI-04/05/06/09）。三个都是开放草稿。ENTITY 远端分支仍等于 base。未见独立已冻结的 ACTION/TIME/ENTITY/PERSISTENCE/COGNITION/APPLICATION 契约。 |

[PR #9](https://github.com/EugeneGao-nju/Autolife--game_version/pull/9) · [原 FAIL](https://github.com/EugeneGao-nju/Autolife--game_version/blob/622a3e2200a8fb2cbbf4031c8a9386cc205ae543/docs/test/WORLD_RULES_INDEPENDENT_REVIEW.md) · [场景冻结记录](../releases/SCENE_SYSTEM_V1.0.0_FREEZE.md)

## 逐项判定

WR 为 WORLD_RULES.md，DATA 为数据契约，CMD 为命令契约，行号指固定 head。各 WR-R 编号是修订者有限参考断言，I01–I05 是本轮独立见证。

| 原问题 | 复审结果及证据 | 开放依赖或补验 |
| --- | --- | --- |
| **B01** | **闭合**。WR 77–93、DATA 55–64 定义有限分区和全体合取。P01/P02 原析取越界仍可重现，R01 覆盖三条两两兼容而联合空解；I01 两字段各有可行投影但联合为空，必须拒绝。 | J1 真注册目录、分区覆盖和类型演化验证。 |
| **B02** | **闭合**。WR 336–351、DATA 39–41 要求旧新范围、递归依赖和子规则重验，暂停保留保护，终结版本不能复活。R02 验跨域限制移除权、恢复权、成员和重挂。I02 复现重挂与成员变化时首次命中。定时激活与保障联动见 RR-01。 | J1/J3 联验 SCENE 的真实归属、SOCIETY 成员写入和定时变更。 |
| **B03** | **闭合原绕过**。WR 159–163、357–359、DATA 70 锚定已提交根，候选不能给本批添加批准者、改信任配置或提供自己的验证器。R03 覆盖两节点环、撤销祖先、绑定调包、L0 正例。批准在提交点失效仍应拒绝；和保障的合成顺序见 RR-01。 | J1 真实认证根、签名/信任边界与撤销并发。 |
| **B04** | **闭合**。WR 184、DATA 68、CMD 23–24 要求同提交序位重算或等效屏障，覆盖命中、未命中、空范围、归属、成员、期限和规范化意图。R04 重跑撤权两种顺序，I02 不改任何规则内容便改变全量命中。 | J1 ACTION/PERSISTENCE 证明真实提交屏障，与各来源用同序位。 |
| **B05** | **有条件**。WR 361–365 直接继承 D09/D10/D12/D13/D14、X1。R05、场景 rc.4、I03 均支持更早到达、同刻先排期硬边界、普通/魔法区别、应急与退出容量；I04 暴露尚未批准落地的未来规则与既有承诺的组合条件。 | **RR-01**；J3 按 X1 证明水位、唯一终态、排他落点和公平退出。 |
| **B06** | **闭合**。WR 184/375–378、CMD 15/18–19 分开全量权威评估、授权输出和独立审计。R06 中隐藏硬禁令仍拒绝，I02 中隐藏匹配参与依赖集合。 | J4 在角色、后台、资源/回执入口实证隔离。 |
| **B07** | **闭合设计边界**。WR 367–371、DATA 70/74、CMD 26 规定隔离暂存、联合可见点、未知结果关闭、提交后只重放、X1/X2 分工。候选 R07 仅为 Python 对象模型；I05 用两个合成 SQLite 文件重开，见证暂存和发布可分、缺域关闭。 | J2/J3 真实持久协调、并发读写、崩溃及 X1 同库事务。I05 不实现生产协调，也不模拟 OS 断电。 |
| **M01** | **闭合**。WR 133/332 使每条被违反义务需要明确可违规路径，社会许可无法越过 HARD，只有已提交事实进入后果去重。R08 报到反例和合法违规、硬禁令、未提交及重复对照通过。 | J6 与 #10 验成员状态、后果自身授权及多义务合成。 |
| **M02** | **闭合设计边界**。WR 268–276 逐类指定预估、预留、消费、释放、不可逆履约和持续维护。R09 五类各有正反例，撤权释放未扣资源，已实际投入保留记录。 | J5 资源权威、实际消费点、并发和故障回退；#11 CI-06 对齐前保持关闭。 |
| **M03** | **闭合**。DATA 74、CMD 23 规定先世代和主体、再幂等查找及当前读取权；X2 和持久义务用联合检查点重绑。R10 相同投影的跨世界、线、世代和调用身份均拒绝。 | J2/J4 完整、局部和新分支恢复，含旧回执和旧外部凭证。 |
| **M04** | **闭合设计边界**。WR 375–378、CMD 43 将授权和世代校验置于条件命中、缓存、重定向及回执之前。R11 跑 12 个合成输出路径；G-S04A、B 保留。 | J4 的真实资源服务器、授权投影与计时仍未测；#12 PI-04/09 仅候选。 |
| **M05** | **闭合**。WR 115/161–163、CMD 29–43 规定有限区域 L1 委任、L0 优先、首期关闭 L1 转授及入口规范化。R12 覆盖角色、网页/模型、自动/强制、后台、批量与恢复等。 | J1/J4/J5 枚举真实入口及别名、验证各门。 |
| **M06** | **有条件**。WR 290–295、348/351/355 已分离模拟、审计和授权时钟，合法已发布规则默认独立于制定者期限。R13 停复机正反例通过，未覆盖待激活规则在同刻失去批准及保留旧义务。 | **RR-01**；J2/J3 确认归属时钟，持久化同刻排序和失败终态。 |
| **N01** | **闭合**。TRACE 14/20/53 以 WR-T31/32、R14、J7 分离低生存压力与认知循环；有限模型能检出生活调度替代认知。 | J7 验真实玩法负载、死亡和身份引用保留。 |
| **D-01** | **维持移交**。能力数值、容量及场景概率等交 ENTITY/TIME/CONSTRUCTION/ACTION 和负责人。已有逐类结算判据。 | J5/J7，未通过则能力配置和相关联动关闭。 |
| **D-02** | **维持移交**。制度、成员关系与惩罚细节由 SOCIETY。当前 #10 是候选，不能作为冻结制度事实。 | J6、SC-14/G-S07，真实违规路径及制裁关闭。 |
| **D-03** | **维持移交**。HTTP、令牌、数据库物理协议及工程实现交对应系统。 | J1–J4 以及 M07–M10、G-S02/03/04A/04B/06/08。 |

## 冻结前条件 RR-01 · 未来边界的失败分支与既有保障

**设计缺口。** WR 348 允许基于已验证排期处理定时边界，359 同时要求切换时重新核验当前批准，363–369 要求承诺在整个时间范围合法可兑现，并保护有效结算顺序。正文缺少一条显式判据，说明待激活、仍可失败的规则可以提供什么资格，以及激活在有效序内被拒绝后怎样完成该条目的终结。R05 单独检查排序和保障，R13 单独检查管理授权和已发布规则，二者的正向结果没有覆盖这一组合。

**最小反例。** 合成世界中的普通秘境访客准备在 tick 20 通过预留返回格 F。到时原本合法的唯一资格窗口关闭。一个尚未发布的 L0 变更拟在 tick 20 为 F 打开新窗口，其审批仍需在激活提交点复核。若准入只按当时已验证的排期把 F 计作连续合法，且没有独立退路，tick 20 中更早接纳的硬边界先使该变更所依赖的批准到期。激活必须拒绝，F 便无法兑现。强行激活违背当前批准，跳过未终结事件违背 D13/X1，让访客继续依赖 F 违背 D09。魔法应急资格也可使用同一夹具。I04 输出在“暂定激活成功”时有 F、审批到期时无合法格的分歧，并给出独立替代格和已发布有效窗口两个正向对照。这是规范组合见证，尚无生产规则引擎可观察。

**最小改动。** 在 WR §§10.1/10.4、CMD 25–26 增加可判定的区分：

1. 按已提交规则集解析预先合法发布的有效窗口。管理授权期按已批准时钟处理，已发布且明确联动授权的规则仍依其有效条件。
2. 仍需在切换点复核的待激活规则，证明现有承诺时应计入它未生效的结果。没有独立合法续接或兜底时拒绝准入或相应变更。未知提交按 §10.5 保持阻断并查询权威结果。
3. 明确到达有效序位且确认无权激活时的确定性拒绝/无效终态。说明其持久单次记录怎样与序位前进一致，保护未完成的其他条目及 X1。加入 WR-R05/R13 共同复验，比较同刻较早撤权、合法预发布、替代应急/退出、重复处理和未知结果恢复。TIME、认证、ACTION、SCENE、PERSISTENCE 联签语义，保持冻结场景原文。

## 实际运行记录

所有命令在固定树运行，另注明历史树。工具及依赖为 Cloud Linux、Python 3.12.14、Node 24.22.3、TypeScript 地图探针 5.8.3、系统 Chromium 156.0.8078.79，前端及后端使用仓库锁定依赖。测试中的 SQLite、浏览器服务和世界均为本地合成夹具。

| 实际命令（路径以仓库根为准） | 退出与结果 |
| --- | --- |
| 原报告工作树 `python3 prototypes/phaser-spike/tests/world_rules_review/independent_probe.py` | 0，原 SHA 与 P01–P08 全输出。旧命中未变、新集合变化；有效到达和错误处理时刻结果分歧；隐藏规则先裁剪会失去阻断。 |
| `PYTHONHASHSEED=0 python3 prototypes/phaser-spike/tests/world_rules_review/revision_probe.py` | 0，74 个断言输出组和 1 行汇总，WR-R01–14。 |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py`；`python3 prototypes/phaser-spike/tests/map_review/verify_docs.py` | 均 0，27 组；20 地图/44 世界决策、33 Tiled 行及门检查通过。 |
| `npm exec --yes --cache prototypes/phaser-spike/.work/wr-v020/npm-ts --package=typescript@5.8.3 -- tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/wr-v020/map`；`node prototypes/phaser-spike/.work/wr-v020/map/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json` 输出到同目录 `typescript-output.json`；以该 JSON 为参数运行 `python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py` | 三步均 0，34 组，含 28 轴向和 4 镜头向量。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc2_probe.py`、同目录 `rc3_independent_probe.py`、`rc4_probe.py`、`rc4_independent_probe.py` | 全部 0，rc.2 汇总通过；历史独立见证 25；rc.4 为 43 加 8。 |
| 从原场景历史 `c8ee03e00cb13f26837b09ad26f96c0f229b132c` 单独检出，运行 `python3 prototypes/phaser-spike/tests/scene_review/rc3_probe.py` | 0，61 组；使用历史 v3 Schema，当前冻结 v4 用 rc.4。 |
| 从原型根 `.venv/bin/python -m pytest -q tests --basetemp=.work/wr-v020/pytest`、`npm --prefix client run build`、`SPIKE_CHROMIUM=/usr/bin/chromium npm --prefix client test` | 均 0。25 pytest 通过，构建成功，原型指针/触控通行、遮挡、重启持久性、连接恢复通过。最初并行启动的浏览器用例因 venv 缺 uvicorn 首次退出 1。仓库 lock 未提供包哈希，自加的 `--require-hashes` 安装尝试也退出 1；按 README 使用仓库固定版本 lock 完成安装后重跑成功，未改 lock。 |
| 从原型根 `SPIKE_CHROMIUM=/usr/bin/chromium node tests/browser-negative.mjs` | 0；合成页面异常、未处理拒绝、崩溃及关键本地请求失败均使子运行器按预期退出 1。 |
| `python3 prototypes/phaser-spike/tests/world_rules_review/rereview_probe.py` | 0。I01 `(True, True, [])`，I02 从无命中到 `other-ban`、`hidden-ban`，I03 顺序为早到达、期限、同类后续边界、到达、外部写，拒绝历史插入；I04 给出 `(('future',), (), ('independent',), ('future',))` 与撤权、激活、到达的有效顺序；I05 原始混合 `(3,2)` 时公布 `(2,2)`，双边就绪先维持 `(2,2)`，公布后重开为 `(3,3)`，缺域为 closed。仅有限组合和最小持久模型。 |
| `git diff --check 9d32e57 6d6f3f0`、限定冻结路径的 `git diff --exit-code`、两张 D01–D05 原表 `diff` | 均 0、无输出。 |

## 交付与开放状态

报告和独立探针使用独立分支 `review/p0-world-rules-v020`，父提交为固定候选 SHA。候选、main 和原 FAIL 提交均未改动，无新增 PR、评论、指派、通知或合并。RR-01 复验前先保持该类承诺路径关闭。工程门仍受真实认证、调度、事务、资源、披露和认知接口的确认及验收约束。未启动 P1 或读取真实数据。

[复验探针](../../prototypes/phaser-spike/tests/world_rules_review/rereview_probe.py)
