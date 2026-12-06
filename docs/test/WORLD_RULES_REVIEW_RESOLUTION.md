# WORLD_RULES P0 独立审查缺陷修订记录

2026-12-05（Europe/Berlin） · 设计候选 v0.2.0 · **REVISED — PENDING INDEPENDENT RE-REVIEW**

## 1. 锁定基线与决策证据

| 对象 | 固定版本或提交 |
|---|---|
| 仓库、环境、交付 | EugeneGao-nju/Autolife--game_version，Codex Cloud Autolife--game_version，`docs/p0-world-rules`，[现有 Draft PR #9](https://github.com/EugeneGao-nju/Autolife--game_version/pull/9) |
| 修改前、本地分支起点、原独立审查对象 | `cf47f4c55a19dac273202cb69fd46e74f272abe8`，远端分支、PR head 与 API 一致 |
| PR base、merge-base、场景正式冻结基线 | `9d32e570955683b0b987d99d79813e05c1e1ea82`，原本地 `work` 工作树干净，原差异为六份 WORLD_RULES 文档 |
| 独立报告和探针 | `622a3e2200a8fb2cbbf4031c8a9386cc205ae543`，分支 `review/p0-world-rules-independent`；原结论 **FAIL**，7 BLOCKER、6 MAJOR、1 MINOR、3 DEFERRED |
| 总体与治理 | 上述 base 的 AGENTS、TDD v0.1.0、仓库布局 v0.1.0、ADR-002 草案、WORLD_ARCHITECTURE v1.0，W-008/009/029 使用现行修订 |
| 地图冻结 | 上述 base 的 MAP_SYSTEM、MAP_DATA_CONTRACT、MAP_COMMAND_CONTRACT、TILED_COMPATIBILITY、MAP_ACCEPTANCE 及 MAP_DESIGN_REVIEW/FINAL，v1.0.0，map/map_object Schema v2 |
| 场景冻结 | 上述 base 的 SCENE_SYSTEM、SCENE_DATA_CONTRACT、SCENE_COMMAND_CONTRACT、SCENE_DECISIONS、SCENE_REVIEW_RESOLUTION、SCENE_ACCEPTANCE、冻结发布记录及 rc.2/3/4 审查、修订、追踪材料，v1.0.0，Scene Schema v4，以 RC4 独立复验 `50d2643adf21b6cae9b86fcea5e44278d5e96bb8` 为冻结依据之一 |
| 相邻候选 | [Draft PR #10](https://github.com/EugeneGao-nju/Autolife--game_version/pull/10) `7e9f1c295f141815b09fe0a836e60ee6c31b03a2`，SOCIETY v0.1.0 的设计、决策、接口、验收及状态报告 |

原始 [FAIL 报告](https://github.com/EugeneGao-nju/Autolife--game_version/blob/622a3e2200a8fb2cbbf4031c8a9386cc205ae543/docs/test/WORLD_RULES_INDEPENDENT_REVIEW.md)与[见证探针](https://github.com/EugeneGao-nju/Autolife--game_version/blob/622a3e2200a8fb2cbbf4031c8a9386cc205ae543/prototypes/phaser-spike/tests/world_rules_review/independent_probe.py)原样保留。P01–P08 所验证的原始见证语义保持，退出 0 表示见证成立。修订者只执行有限模型参考断言，正式工程验收 **NOT RUN**。

保留 [负责人决策 §1](../design/WORLD_RULES_DECISIONS.md#1-已批准决策)原文字与来源列及[主规范 §0.1](../design/WORLD_RULES.md#01-已批准且不可在本轮擅自改写的决策)原表。D01 严格四层单向、D02 自动继承与收紧、D03 同级冲突拒绝、D04 根本可合法改、D05 0 的局部及授权内全局权均保留。批准治理属于游戏世界法则之外的工程完整性约束。Q01–Q08 以及 A–D 登记于决策 §2，对应显式替换条件及重新验证范围。暂未发现必须修改冻结上位规范的冲突。

## 2. 逐项修订及独立复验输入

WR-R01–14 对应下表参考断言组。所有 B、M、N 条目当前为 **REVISED_PENDING_REVIEW**。下表每项有原始反例、期望和合法正例。规范、DATA、CMD、不变量与联合门的定位见 [TRACEABILITY](WORLD_RULES_TRACEABILITY.md#决策反例与独立复验)。第 5 节记录各组共同命令、实际输出及退出码。

| 缺陷 / 断言 | 原反例 | 修订后预期及合法正例 | 工程复验及边界 |
|---|---|---|---|
| B01 / WR-R01 | A1–A6、P01/P02，父型分别允许 a/b 与 a/c，析取放行 b/c；同级匹配易误当冲突 | 完整合取只允许 a。拒绝上限扩大、放宽主体和条件删除。合法收紧、兼容相交及无额外规则但独立授权均可通过。三条两两兼容但整组无共同解阻断 | WR-J1，实际类型注册及分区闭合待证 |
| B02 / WR-R02 | P03、A3/A4，只有 Y 管理权，移动原 X 限制；暂停、空间重挂或成员变更改变历史 scope | 验证旧、新和依赖闭包，确有旧移除与新发布且重验子规则才允许。暂停保护不变，撤销须核义务，唯一有效版本，恢复重验当前授权 | WR-J1/J3，实域继承及影响完整性 |
| B03 / WR-R03 | P04/C1，候选新增批准者或改信任配置后自批，A/B 循环，撤销祖先仍复用 | 整批锚到已提交根，批准绑定十类基准/内容证据。调包、变更基准、权限过期均拒绝。已提交授权链支持独立批准 L0 | WR-J1，真实认证根、签名与治理隔离 |
| B04 / WR-R04 | P05/C2，v7 ALLOW 后 v8 撤权先提交，旧命中未变但新增 DENY | 提交点重算匹配和负依赖。行动先提交的事实保留；撤权先提交不写。测试空范围、开始/到期、空间/成员变化、意图替换及无关授权写 | WR-J1，跨域竞态和等效屏障须真实验证 |
| B05 / WR-R05 | P06/E1，到达 10、到期 15、处理 20；源、目标同时非法且唯一应急格资格被撤；两住户共享单份资源 | 依据有效序，早到达合法，同/晚时刻按通道类型。空随机集用独立应急；移除唯一保障拒绝，合法全迁移可提交。独占资源不可复用，独立格与可续接再生时隙允许 | WR-J3，RC3-01–05、RC3-10，长期公平、实际地图、预定边界、随机与退出同提交；故障水位另见 WR-R07 |
| B06 / WR-R06 | P07，过滤掉隐藏根本禁令使角色通过，或回执泄露规则 | 隐藏规则仍拒绝，缺事实关闭，获准内部审计看到真实引用；外部授权投影及缓存不具有写权限 | WR-J4，真实隔离与 B06/M04 全路径联合复验 |
| B07 / WR-R07 | P07/C2/E2，规则和迁移形成 v3/M2 或 v2/M3，ACK 重试重复收费 | 隔离准备、完整发布及联合重启；两个混合态均拒绝，合法前后态可用；各断点、未知提交、ACK、投递、同 ID 异内容及水位断言 | WR-J2/J3，真实协调与耐久性、完整检查点、X1/X2 |
| M01 / WR-R08 | F1–F4，硬许可成立而未经许可跳过报到，预判或重投产生社会惩罚 | 需明确可违规路径，HARD 与 NORMATIVE 各自判定。正常合规或明确获准违规可提交，仅已提交事实一次处理 | WR-J6，制度程序、角色变化、后果自身权限和实际投递 |
| M02 / WR-R09 | 两请求同读余额 1 各预留，失败同时退款与重复扣费 | 逐类前置权限和资源权威，五类分别以不同前置测试。合法发布消费一次；拒绝及撤权无虚假完成，已实际不可逆材料保留审计 | WR-J5，正式唯一消费点、资源服务和各类已批准数值 |
| M03 / WR-R10 | P08，相同可见版本和 command id 误取旧世界、时间线或世代回执 | 上下文验证先于任何回执查找。当前获准同内容可重取；内容替换或读取撤权拒绝。联合恢复重绑合法义务 | WR-J2/J4，RC2-06、RC3-08/11，各类恢复和跨版本复验 |
| M04 / WR-R11 | 隐藏版本改变公开 ETag 或游标，已撤权的旧 URL 可返回 304 | 仅隐藏规则或隐藏空间版本不同的配对夹具保持同等输出；授权、世代和阶段门先于缓存和取回，正常获准响应可见 | WR-J4，G-S04A 后 G-S04B；运行期按威胁模型验证计时、请求分区及资源服务器 |
| M05 / WR-R12 | X 的 L1 委任被误作全域；后台/建设别名或居民升级绕过批准 | 统一入口表。授权内 L1 可用，越域或违 L0 拒绝，持有身份或技能仍需独立逐操作权；入口开关、认证和授权分别检查 | WR-J1/J4/J5，真实调用清单和别名规范化、作用域及阶段门 |
| M06 / WR-R13 | 停机从真实时钟事后推进世界到期，复机复用已过期后台授权，发布规则误失效 | 假时钟分别推进审计与世界，认知冻结，独立发布规则与持久义务续接，恢复后按有效时间到期；历史解释仅追加 | WR-J2/J3，TIME/认证须确认时钟和密封序位；联动规则先行预检 |
| N01 / WR-R14 | W-012 原连停机测试，即使连续觅食也会通过 | WR-T31/32 分别覆盖轻量补给与原认知主体地位，测试生存抢占及替换主循环的失败对照 | WR-J7，在玩法负载验证，夹具次数仅用于断言 |

## 3. DEFERRED 移交

| 条目 | 状态、责任 | 前置、具体断言与关闭门槛 | 阻塞 |
|---|---|---|---|
| D-01 数值与配置 | DEFERRED_WITH_GATE，ENTITY/TIME/CONSTRUCTION/ACTION 和负责人 | WR-J5：能力边界、容量不足、不可逆结算、并发成本、失效恢复；按 W-012 验低压；场景 D03 数值由相关方批准 | 对应能力配置及开放 |
| D-02 制度和惩罚细节 | DEFERRED_WITH_GATE，SOCIETY | WR-J6、SC-14、G-S07，F1–F4，程序和成员有效，制裁独立验证，不扩大硬权限、虚假或重复执行 | 对应制度、社会违规及制裁 |
| D-03 传输与生产实现 | DEFERRED_WITH_GATE，ACTION/APPLICATION/PERSISTENCE 与依赖系统 | WR-J1–J4，保留 M07–M10 和 G-S02/03/04A/04B/06/08，验证真实提交、查询隔离、生产恢复及传输等效 | 未过门的真实写入、查询、认知输入、激活及恢复 |

## 4. 冻结一致性与跨系统协调

冻结 SCENE 的 D09、D10、D12、D13、D14、X1、X2 直接适用：每次普通秘境访问独立且联合可兑现，应急和随机合法性由 SCENE/MAP 证明，D13 已封口序位不可插入，X1 水位与状态同事务，X2 逐实际收件人覆盖未确认投递和联合恢复。普通通道与魔法通道维持冻结区别。保留 G-S04A 先于真实输出、G-S04B 后验感知、G-S05 缺失观察、G-S06/08 检查点及 G-S07 高级生命周期顺序。地图格、占用、入口及版本仍属既有权威，既有信封和 Schema 形状沿用。基线除 WORLD_RULES 文件和修订探针以外字节差异为空。

可见分支与全部状态 PR 检索发现 #10 的 SOCIETY 候选及 ENTITY 远端分支（指向冻结 base，无独立提交）。ACTION、TIME、ENTITY、PERSISTENCE、PERCEPTION、CONSTRUCTION、COGNITION、APPLICATION 未见独立正式设计，现有约束见固定总体/地图/场景和 #10 的候选接口。#10 的 SOC-I04、SOC-D12–16、20–24 和 T09–10/12/14/16/19–21/30/34–36 作为协调依据。SOCIETY 候选的制度暂停若会改变规则义务，应送 WR 有效前后态影响门；纯程序状态暂停保持现有保护。成员变化、终止及规则引用迁移由 #9/#10 联验，接口尚待双方确认，保持各自权威。预算账本属于 SOCIETY/Runtime 候选，不能用于补写 X1 权威结算。未发现要求改动冻结文件的冲突。

| 接口 | 依据和未决责任 | 关闭门与断言 |
|---|---|---|
| WR-I01 ACTION | 冻结 MAP/SCENE 提交及 X1，TDD 行动状态机为总体草案。待确认规范化动作、完整适用集提交验证、资源预留及不可逆履约点 | WR-J1/2/3/5；撤权竞态、双提交顺序、幂等 |
| WR-I02 ENTITY/认证 | W-017/018、S0707、场景 R14；六权、身份/身体及权威资源。待确认真实可信根、撤销、排他资源及死亡保留认知引用 | WR-J1/5/7；撤权、死亡/恢复以及并发资源 |
| WR-I03 MAP | 冻结 v1.0.0 三规范，唯一物理格、边、位置、占用约束 | M07/M09、G-S01；真实占用与跨场景合法性 |
| WR-I04 SCENE | 冻结 v1.0.0，重挂前后作用域、通行、应急与秘境承诺 | WR-J3，RC3-01–05、10 |
| WR-I05 TIME | W-008/009、D13/X1；待确认时钟、有效序、封口和水位、停机与后台安全钟协调 | WR-J2/3，RC3-04；假时间及真实调度联验 |
| WR-I06 PERCEPTION | G-S04A/B、S1011、W-024/028；授权视图、缓存隔离及侧信道威胁模型待实测 | WR-J4，RC3-08；禁止隐藏版本或后台审计混入角色视图 |
| WR-I07 PERSISTENCE | W-038–044、X1/X2；一致态切换、事务、世代、检查点与持久投递须确认，跨库协议待定 | WR-J2/3/4，M08、RC3-04/09/11；未完整则不切换 |
| WR-I08 CONSTRUCTION | W-030–036、冻结地图受控构造；待确认蓝图、容量、资源和受控交付点 | WR-J5、G-S07、M09/M10；普通/强制/别名共用验证 |
| WR-I09 SOCIETY | W-023、SC-14 及 #10 候选；成员变化、程序及真实后果，角色升级不扩权 | WR-J6，SC-14/G-S07；F1–F4、联合退出 |
| WR-I10 COGNITION | W-009/024–029、X2/R10；来源授权、实际收件人、既有证据与认知主体 | WR-J4/7，G-S04B/05/06、RC3-09，重放及撤权 |
| WR-I11 APPLICATION | 冻结 MAP/SCENE 入口和授权投影；传输、权限凭证和缓存机制仍待 ADR-006 | WR-J1/4，G-S02/04A、RC2-06、RC3-08/10 |

## 5. 修订者实际执行

Codex Cloud Linux，Python 3.12.14、Git 2.56.1、GitHub CLI 2.46.0，Node 24.22.3、TypeScript 5.8.3、jsonschema 4.26.0、SQLite 3.53.1。已有原型 Python 测试使用仓库 `server/requirements.lock` 安装至原型工作区；地图 TypeScript 使用固定版本及原型缓存。无生产依赖变更。测试输入均为合成数据或既有公开上游格式/冻结仓库夹具。

| 命令（仓库根执行，另有注明时除外） | 退出码和可核对输出 |
|---|---|
| `PYTHONHASHSEED=0 python3 prototypes/phaser-spike/tests/world_rules_review/revision_probe.py` | 0；74 个输出断言组（其中有限组合遍历 512 组），下附完整标准输出，供 WR-R01–14 按缺陷标签复跑 |
| `git show 622a3e2:prototypes/phaser-spike/tests/world_rules_review/independent_probe.py`，将原字节送 Python，`__file__` 设置为原仓库路径以解析固定 SHA | 0；打印 `review_sha=cf47f4c55a19dac273202cb69fd46e74f272abe8` 及 P01–P08，原反例见证成立，含 `"old_matches_unchanged": true`、`"commit_fence_would_commit": false` |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py` | 0；`Total: 27 assertion groups passed` |
| `python3 prototypes/phaser-spike/tests/map_review/verify_docs.py` | 0；`PASS 20 map decisions, 44 world decisions, retained rc.2 report, 33 matrix rows, M01–M13, archive paths` |
| `npm exec --yes --cache prototypes/phaser-spike/.work/npm --package=typescript@5.8.3 -- tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/wr-map`；`node prototypes/phaser-spike/.work/wr-map/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json > prototypes/phaser-spike/.work/wr-map/typescript-output.json`；`python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/wr-map/typescript-output.json` | 全部 0；`Total: 34 rc.3 assertion groups passed` |
| `python3 prototypes/phaser-spike/tests/scene_review/rc2_probe.py` | 0；`PASS offline probes including deliberately reproduced counterexamples` |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_independent_probe.py` | 0；`25 independent witness assertions; X cases reproduce gaps, not engine failures.` |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_probe.py` | 当前树退出 1，`AssertionError: empty v3 package accepted and v2 rejected`。改在原历史 `c8ee03e00cb1` 对应 worktree 执行同命令，退出 0，`PASS rc.3 offline reference assertion groups {'A': 14, 'B': 17, 'C': 7, 'D': 9, 'E': 14} 61`。冻结 v4 用 rc.4 探针验收 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 0；`PASS rc.4 reference assertions {'A': 15, 'B': 8, 'C': 16, 'D': 4} 43` |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 0；`PASS 8 independent rc.4 extension assertions` |
| 从原型根执行 `.venv/bin/python -m pytest -q tests --basetemp=.work/wr-pytest` | 0；`25 passed in 1.27s` |
| `git diff --check`、`git diff --cached --check`，相对冻结 base 限定非 WORLD_RULES 修改路径的差异检查 | 0，均无输出；原始负责人决策表逐行比较一致 |

各参考断言覆盖有限模型。真实 API、生产事务并发、实际授权服务、真实存档/断电恢复、生产跨库原子性、真实查询和计时、真实认知、模型及设备测试均 **NOT RUN**。地图/场景既有探针只能为其各自离线参考输入提供回归证据。余下的实际语义确认以 WR-J1–J7 为准。

<details>
<summary>修订参考探针实际标准输出</summary>

```text
PASS B01 P02 conjunction and rejected disjunction: ({'a'}, {'c', 'b'})
PASS B01 finite joint composition and subset partitions: 512
PASS B01 P01 tighten, enlarge subject, raise ceiling, remove condition: (True, False, False, False)
PASS B01 partial/full/disjoint/compatible/three-way conflict: (('b',), ('a', 'b'), (), (), ('a',))
PASS B01 hard deny, unknown, closed, missing grant, independent base operation: (False, False, False, False, True)
PASS B02 P03 move checks both domains and downstream closure: (False, True, False, False, False)
PASS B02 suspended protection remains: (False, False, True)
PASS B02 restore/replacement require current authority: (False, False)
PASS B02 reparent/membership/expiry require old and newly effective closure: (False, False, False)
PASS B03 P04 independent L0 approval, self-add, cycle, revoked ancestor: (True, False, False, False)
PASS B03 candidate cannot add a needed approval edge in the same batch: (False, True)
PASS B03 approval binds every field, actual trust and time: ((False, False, False, False, False, False, False, False, False, False), False, False)
PASS B03 delegated scope, operation and deadline: (True, False, False, False)
PASS B04 original hit versions unchanged but additional applicable deny blocks: (True, False)
PASS B04 P05 commit order ('action', 'revoke'): ['letter']
PASS B04 P05 commit order ('revoke', 'action'): []
PASS B04 new matching rule, empty domain, start and expiry, reparent, member, intent binding, unrelated: (False, (), True, False, True, False, False, False, True)
PASS B05 delayed processing uses previously effective arrival, not worker time: ([('arrived', 'target')], ('ruptured', 'safe'))
PASS B05 D13 delayed queue sorts by effective tick and same-tick priority: ['arrival', 'expiry', 'external-write']
PASS B05 P06 arrival 10 processed 20; same tick and late rupture; ordinary interruption: (('arrived', 'target'), ('ruptured', 'random'), ('ruptured', 'safe'), ('interrupted', 'source'))
PASS B05 source and target both illegal; removing the sole emergency lease is rejected: (True, False, ('ruptured', 'safe'))
PASS B05 joint leases: one resource, service windows, reverse readiness, denial and migration: (False, True, False, False, True, False)
PASS B06 P07 hidden denies, trusted diagnosis, missing fact and no view credential: ((False, ('hidden-v1',)), (False, ('hidden-v2',)), False, False)
PASS M04 query: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 error: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 etag: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 cursor: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 cache: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 conditional: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 prefetch: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 resource: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 redirect: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 old-url: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 old-token: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS M04 receipt: paired, revoked, stale generation, gate closed: (True, True, 'unavailable', 'unavailable', 'unavailable')
PASS B07 prepare: complete persisted state, restart and retry: (True, True, True)
PASS B07 migration: complete persisted state, restart and retry: (True, True, True)
PASS B07 fee: complete persisted state, restart and retry: (True, True, True)
PASS B07 receipt: complete persisted state, restart and retry: (True, True, True)
PASS B07 event: complete persisted state, restart and retry: (True, True, True)
PASS B07 watermark: complete persisted state, restart and retry: (True, True, True)
PASS B07 switch: complete persisted state, restart and retry: (True, True, True)
PASS B07 unknown_before: complete persisted state, restart and retry: (True, True, True)
PASS B07 unknown_after: complete persisted state, restart and retry: (True, True, True)
PASS B07 ack: complete persisted state, restart and retry: (True, True, True)
PASS B07 delivery: complete persisted state, restart and retry: (True, True, True)
PASS B07 mixed bundles rejected, idempotency, watermark cannot cross pending event: (None, None, 'applied', 'id-conflict', 9)
PASS M01 F1–F3 explicit exception, compatible compliance, D03, hard veto: ('path-closed', 'allowed-violation', 'compliant', 'normative-conflict', 'hard-deny')
PASS M01 F4 only authoritative fact once: 1
PASS M02 materialize-acquired-source: prerequisites, estimate, exclusive hold, revoke, replay: ((False, False, False), (1, 1, 'free'), True, False, False, 'free', False, True, True, 'consumed', True)
PASS M02 map-private-cognition: prerequisites, estimate, exclusive hold, revoke, replay: ((False, False, False), (1, 1, 'free'), True, False, False, 'free', False, True, True, 'consumed', True)
PASS M02 shape-blueprint: prerequisites, estimate, exclusive hold, revoke, replay: ((False, False, False), (1, 1, 'free'), True, False, False, 'free', False, True, True, 'consumed', True)
PASS M02 create-space: prerequisites, estimate, exclusive hold, revoke, replay: ((False, False, False, False), (1, 1, 'free'), True, False, False, 'free', False, True, True, 'consumed', True)
PASS M02 make-law: prerequisites, estimate, exclusive hold, revoke, replay: ((False, False, False, False), (1, 1, 'free'), True, False, False, 'free', False, True, True, 'consumed', True)
PASS M02 approved actual irreversible material survives failed build without success fact: (False, True, False, 'consumed', False)
PASS M03 P08 identical view different world/line/generation/subject before lookup: ('context-rejected', 'context-rejected', 'context-rejected', 'context-rejected')
PASS M03 current readable replay, revoked read, altered content: ('success', 'unavailable', 'id-conflict')
PASS M05 role: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 model: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 web: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 manage: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 bulk: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 admin: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 auto: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 timer: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 forced: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 alias: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 restore: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 resource: trusted permitted, spoofed, ungranted, disabled: (True, False, False, False)
PASS M05 L1 regional delegation, out-of-scope, L0 denial: (True, False, False)
PASS M06 stopped world and cognition, expired admin, published rule and retained obligation: (10, 4, False, True, True)
PASS Q01 historical fact, appraisal and evidence survive append-only interpretation: ('fact', 'appraisal', 'evidence', 'new interpretation')
PASS M06 resumed effective boundary: ('ruptured', 'E1')
PASS N01 WR-T31/32 provisioned needs and cognitive schedule: (True, ('ORIENT', 'PLAN', 'BROWSE', 'APPRAISE', 'CONSOLIDATE', 'WRITE'), False, False)
PASS revision reference assertions (finite synthetic semantics)
```

</details>

## 6. 独立复验交接

1. 锁定 PR #9 当前交付 head，核对 base、merge-base、差异、工作树及负责人原表。原审查材料从固定 SHA 读取。
2. 重跑 P01–P08 以及 WR-R01–14，逐项按 §2 的反例、正例和预期判断。重点针对联合空解、前后作用域和下游引用、批准调包与基准变化、权威提交点竞态、D13 与真实处理时刻区别、可共同兑现承诺、双向混合态与未知提交、社会违规路径、五类能力不同代价、世代、回执授权及停机。
3. 重跑 §5 地图、场景和原型离线回归；历史 rc.3 在原树执行。见证成功保持原含义。RC3-01–05、08–11、RC2-06 及 X1/X2 按冻结规范检查。
4. 将真实运行条件和开放门逐项报告。计时泄漏、跨库协议、调度及耗尽、受保护查询和失败恢复仍需工程验证。独立复验后由负责人统一决定是否批准冻结。

## 7. RR-01 限定修订与复验

独立复审固定在 `f2200e8f50f16d34e918bfa7fe255d6ea596632c`，候选基线为 `6d6f3f0f01945df8bce48280de8ea999b879ca2b`。原结论 **CONDITIONAL PASS**，唯一冻结条件 RR-01 涉及 B05/M06。RR-01 当前为 **REVISED_PENDING_REVIEW**。[固定复审报告](https://github.com/EugeneGao-nju/Autolife--game_version/blob/f2200e8f50f16d34e918bfa7fe255d6ea596632c/docs/test/WORLD_RULES_V020_INDEPENDENT_REREVIEW.md)

- [WORLD_RULES §§10.1/10.4](../design/WORLD_RULES.md#104-在途结算与持久保障) 区分已发布的未来窗口与附条件排期。准入或相关变更按候选未激活的结果证明退出与应急保障在所需时段可共同兑现。原反例在 tick 20 失去 F，单靠尚未激活的规则时前置拒绝。E 独立合法或 F 的下一窗口已合法发布时可通过，显式联动授权的窗口仍要校验其条件。
- [命令契约 §3](../design/WORLD_RULES_COMMAND_CONTRACT.md#3-提交幂等及返回次序) 定义更早的同刻授权到期、该序位激活拒绝及其后的通行终结。拒绝记录、去重、回执、历史、适用 Outbox 和水位同提交。事务失败或结果未知不可跨过该序位。重开确认未提交后在原序位重试，确认已提交后按当前授权重放原回执。
- WR-R05/R13 联合复验新增下列探针；既有 74 个断言组保留。WR-J2/J3 仍须由 TIME、认证、ACTION、SCENE、PERSISTENCE 联验真实调度、授权期限、提交与恢复。冻结 D13/X1 及地图、场景工程阶段门保持原义。

### 命令和实际结果

命令默认从仓库根执行。Linux Cloud，Python 3.12.14、SQLite 3.53.1、TypeScript 5.8.3。

| 命令或回归路径 | 退出及实测结果 |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 prototypes/phaser-spike/tests/world_rules_review/rr01_probe.py` | 0；11 条实际标准输出如下。初跑发现探针成功分支未返回回执，修正后重跑通过。 |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 prototypes/phaser-spike/tests/world_rules_review/revision_probe.py` | 0；原 74 组通过，最后一行为 `PASS revision reference assertions (finite synthetic semantics)`。 |
| 历史树 `622a3e2` 上 `python3 prototypes/phaser-spike/tests/world_rules_review/independent_probe.py`，历史树 `f2200e8` 上同目录 `rereview_probe.py` | 均 0；P01–P08 与 I01–I05 原见证重现。I04 输出窗口分歧及 `['grant-expiry', 'enable', 'arrival']`。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc2_probe.py`，同目录 `rc3_independent_probe.py`、`rc4_probe.py`、`rc4_independent_probe.py`；从 `c8ee03e00cb1` 历史树运行同目录 `rc3_probe.py` | 均 0；rc.2 汇总通过，rc.3 独立见证 25 项、历史 rc.3 参考 61 组，rc.4 为 43 加 8。 |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py`，同目录 `verify_docs.py` | 均 0；`Total: 27 assertion groups passed`，文档决策和验收门校验通过。 |
| `npm exec --yes --cache prototypes/phaser-spike/.work/npm --package=typescript@5.8.3 -- tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/rr01-map`；`node prototypes/phaser-spike/.work/rr01-map/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json > prototypes/phaser-spike/.work/rr01-map/typescript-output.json`；`python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/rr01-map/typescript-output.json` | 均 0；`Total: 34 rc.3 assertion groups passed`。 |
| 从原型根执行 `.venv/bin/python -m pytest -q tests --basetemp=.work/rr01-pytest` | 0，`25 passed in 2.26s`。 |
| `git diff --check`、`git diff --cached --check`、相对冻结基线的总体／地图／场景／Schema 差异检查 | 均 0，无输出。 |

双实例协调、生产时钟及认证、真实恢复、真实数据和浏览器联调本轮未运行。RR-01 探针仅使用预设队列、有限权限窗口和可重开的临时合成 SQLite 库。其放弃应答模拟 ACK 丢失，故障注入模拟提交前回滚。

```text
PASS RR-01 exit sole pending route: former assumption, corrected admission, actual expiry: (True, False, False)
PASS RR-01 exit independent fallback, published window, published linked window after expiry: (True, True, False)
PASS RR-01 emergency sole pending route: former assumption, corrected admission, actual expiry: (True, False, False)
PASS RR-01 emergency independent fallback, published window, published linked window after expiry: (True, True, False)
PASS RR-01 relevant change cannot allocate the same fallback to both commitments: False
PASS RR-01 effective tick / priority / acceptance order: ('authorization-expiry', 'activation', 'arrival', 'external')
PASS RR-01 earlier expiry commits before activation: ('blocked', 'expired')
PASS RR-01 unknown before commit: reopen sees no rejection, no advance, no bypass: (True, (1, 0, 0, 'E'), 'blocked', 'blocked')
PASS RR-01 lost ACK: reopen finds atomic rejection, receipt, outbox and exact watermark: ((2, 0, 0, 'E'), ('activation', 'activation-cmd', 'rejected-authorization-expired'), ('activation', 'rejected-authorization-expired'))
PASS RR-01 rejection replay and later lawful settlement: ('rejected-authorization-expired', True, 'arrived-E', 'applied')
PASS RR-01 replay after later events does not duplicate or rewind: ('rejected-authorization-expired', True, (4, 0, 0, 'E'), 4, 4)
```
