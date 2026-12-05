# Autolife P0-SCENE-REVIEW-001 · 场景系统独立设计审查

审查日期 2026-12-05（Asia/Shanghai）。候选版本 v1.0.0-rc.1。

## 1. 最终结论

**FAIL，当前候选无法冻结。** 三项阻塞涉及秘境出口的有向可达性、取消通行时的权威位置，以及授权查询开放早于信息隔离门。离线实验通过了结构断言并复现了设计反例。后续应先补足跨模块契约与负向用例，再按候选版本独立复审。冻结权仍由负责人保留。

## 2. 仓库与基线

[PR #4](https://github.com/EugeneGao-nju/Autolife--game_version/pull/4) 审查时开放，目标 `main` 为 `b188492ac45a654e62c5aed7e5f8c1a18576d41d`，提交分支 `docs/p0-scene-system` 为 `624e382c946cabac3d71c6cb93f9ee60816c7e76`。本地 merge-base 与基线一致。GitHub 和本地差异均为七个新增文件，分别是总体、负责人决策、数据与命令契约、Schema、验收及候选自查记录。

按仓库指令和目录规范审查，交叉核对总体技术设计、世界架构、地图系统及数据和命令契约、Tiled 兼容矩阵、地图验收与最终审查、地图机器 Schema。ADR-002 仍为草案；总体技术设计列 ADR-006 为待验证，仓库未见其正文。P0 原型或历史地图实验不能作为场景系统 P1–P6 证据。[版本与目录基准](../REPOSITORY_LAYOUT.md) · [原候选自查记录](SCENE_DESIGN_REVIEW.md)

## 3. 180 项决策追踪

D 表示已有足够静态设计追踪，P 表示部分落实，O 表示有明确遗漏，B 表示关联冻结阻塞。矩阵逐条列出决策原文、设计或契约位置、候选登记用例、可判定断言或缺口。组内上位规范一并列出。

| 模块 | 总计 | D | P | O | B |
| --- | ---: | ---: | ---: | ---: | ---: |
| S01 | 8 | 2 | 6 | 0 | 0 |
| S02 | 12 | 8 | 3 | 0 | 1 |
| S03 | 16 | 2 | 12 | 0 | 2 |
| S04 | 18 | 3 | 9 | 2 | 4 |
| S05 | 18 | 7 | 11 | 0 | 0 |
| S06 | 22 | 8 | 14 | 0 | 0 |
| S07 | 22 | 6 | 15 | 0 | 1 |
| S08 | 20 | 9 | 11 | 0 | 0 |
| S09 | 22 | 9 | 10 | 0 | 3 |
| S10 | 22 | 10 | 10 | 0 | 2 |
| 合计 | 180 | 64 | 101 | 2 | 13 |

22 组验收用例按范围展开后登记 179 个唯一决策。S0416 未列出。S0410 虽列入 SC-05，但该组执行步骤只涉及通行中止、目标删除、重启和断网。SC-20 也不能用同库回滚与投递去重覆盖 S1001–17 的所有行为。[180 项完整追踪矩阵](SCENE_DECISION_TRACEABILITY.md)

## 4. 上位规范兼容性

| 范围 | 兼容结论及需要补足的边界 |
| --- | --- |
| 世界 W-001–006、030–036 | 四级归属、组与归属独立、模板不替换实例、同名及空地点与候选一致。S0210 的秘境仍是四级树内的普通持久场景，须落实名义父级、运行可达与删除事务。跨世界或时间线不可直接改父级。 |
| 世界 W-007–010、021–029 | 候选保留宿主停机冻结、有限自然校正、0 原认知主体和轻认知仅用独立免费 API。补齐暂停与投递时钟、3× 默认与 API 限额独立、真实缺失观察及认知去重的契约与验收。 |
| 世界 W-011–019、028、034 | 候选保留五类身份、物理和工程安全边界。S0602 的创造差异与后台权限分离，场景访问与私人认知分开。地图 M10 的基础权限要求仍有效，P2 真实查询需先有最低可观察等价约束。 |
| 世界 W-037–044 | 局部修改、联合快照、分支和真实经历分离原则兼容。必须定义局部冲突的写集、联合检查点的游标与人格文件一致性、世代过期和同一身份恢复。 |
| 地图 v1.0.0、Tiled v1.11.2 | 局部坐标 int32/z=0、负向扩建、地图锚点和场景图职责兼容。地图模板 Schema v2 与场景导出 Schema v1 分属不同格式。运行导出及通行预留存在接口缺口，Tiled F24–26 的绑定及拒绝仍需用例；完整 33 项要求继续适用。 |
| TDD 与 ADR | 保留模块化单体、P0–P6 顺序、Phaser ADR 草案和传输 ADR 待定状态。P5/P6 的高级范围来自候选决策，不能变成前期垂直切片的隐含依赖。 |

两份审查文件保留全部 180 项场景决策、44 项世界决策、20 项地图决策及 33 项 Tiled 兼容要求原文。R01 与 R14 仅提出如何落实 S0210、S0602。[世界规范](../design/WORLD_ARCHITECTURE.md) · [地图规范](../design/MAP_SYSTEM.md) · [Tiled 矩阵](../design/TILED_COMPATIBILITY.md) · [TDD](../TECHNICAL_DESIGN.md)

## 5. 问题清单

**Blocker 3 · High 7 · Medium 5 · Low 1。** S/D/C/J/A 为候选总体、数据、命令、Schema 和验收文件。行号固定在候选提交。C01–C06 为 §7 的实际离线探针；其他证据为静态比较。验收列描述修订后的可执行条件。

| 编号、级别及位置 | 关联决策、证据与影响 | 推荐修订与验收 | 决策归属及阶段 |
| --- | --- | --- | --- |
| R01 **Blocker** · [S 9](../design/SCENE_SYSTEM.md#L9)、[A 28](SCENE_ACCEPTANCE.md#L28) | S0210、S0311–16、S0612。C02 中 O→A、A→B、A→O，A、B 同弱连通分组而 B 出不去。C03 中临时往返都过期。在同一段，“规划失败整体拒绝”和“无候选记录不可达等待”未区分。可产生无法兑现随机入口的删后状态或被困活体。 | 定义删除前可达性前置条件、退出与临时入口的独立承诺，并在门锁、改图、入口消失、角色权限及期限变化时重验。覆盖多个弱分量、单向死端、场景内入口与出口物理阻隔、无候选、退出撤销及故障回滚。普通角色从合法可进入状态获得可达退出，或该状态不能提交。保留 S0210 的随机入口。 | SCENE/MAP/RULES/TIME，P0 明确，P5 验收。**需负责人明确**无候选时应拒绝上级删除还是允许有期限的不可达过渡，以及普通人与获准封闭秘境的退出承诺。 |
| R02 **High** · [S 9](../design/SCENE_SYSTEM.md#L9)、[D 8–15](../design/SCENE_DATA_CONTRACT.md#L8-L15)、[C 16](../design/SCENE_COMMAND_CONTRACT.md#L16) | S0201–07、S0210、S0311–16、S0812。普通和秘境节点只有 kind，无法从规范判定哪个是受保护管理根；Realm 与 Location/Scene 无独占、一致覆盖判定。随机种子有存储建议，候选集合及顺序、重抽时机、并发同键写入欠定义。可能产生重复入口或移除管理节点。 | 标识或显式配置唯一管理根，L3 核验合法父链、唯一组归属和引用。记录候选集合身份、排序版本、抽取依据、坐标、入口 ID 及回执。两并发同命令+重启拿到同一结果；管理根删除、悬空边、在途依赖或候选变旧时无半成品。 | SCENE/PERSISTENCE/RULES/TIME，P0 契约、P5 验收。保护根和原子性属工程；频率、配额与刷新策略由负责人确认。 |
| R03 **Blocker** · [S 11](../design/SCENE_SYSTEM.md#L11)、[D 20](../design/SCENE_DATA_CONTRACT.md#L20)、[C 21、27](../design/SCENE_COMMAND_CONTRACT.md#L21)、[地图 §4.1](../design/MAP_SYSTEM.md#L72-L80) | S0408–15、S0615、S1007/12。地图步进持续占源；候选跨场景锚点不等同实时占用，未要求排他返回能力的落地写入。C04 在释放源后由他人占用，取消事务遇唯一约束失败。其余影响包括删除源、关门、目标改造后无合法恢复位置。 | 先区分普通步进和跨场景行动。定义 Confirmed/Transit 的唯一逻辑位置及地图占用所有者，保留源占用或等效排他返回声明，目标预留不算位置。同一事务更新行动、占用、落点、通道和事件；无跨等待持锁。明确 `reserve_step/commit_arrival/cancel_step` 适用层，跨场景协调对它们的调用及匹配键须成套定义。夹具含两人抢源/目标、关闭/删除、过期、客户端加载失败、崩溃前后、重复与乱序请求，每一提交后恰有一个权威归属。 | ACTION/ENTITY/MAP/SCENE/PERSISTENCE，P0 定不变量、P1 步进、P2 往返与恢复。沿用源占用属工程；若改变冻结地图规则，需负责人批准。 |
| R04 **High** · [S 8](../design/SCENE_SYSTEM.md#L8)、[D 4、13、18](../design/SCENE_DATA_CONTRACT.md#L4)、[地图数据 11–13、21](../design/MAP_DATA_CONTRACT.md#L11-L21) | S0301–10、S1003/5/7。上位运行地图导出包含 portal；候选允许“引用或投影”，未指定哪个格式可反向读入。模板只有格、目标与落点等，条件、隐藏、配对、生命周期语义不能无损往返。Tiled F24–26 的稳定绑定亦无映射。 | 指定模板初始化和完整快照还原各自入口、确定性 ID、模板默认值、只读旧投影形状及注册表版本，明确仅图写权威。旧消费者读现形，恢复读注册表并核对投影，陈旧投影拒绝或再生成。验证门变更、模板升级、重复导入、未识别 Tiled 引用和失败回滚。 | SCENE/MAP/TILED/PERSISTENCE，P0 契约、P1 编译检查、P2 往返。工程实现，可保留冻结格式；若改变冻结格式则送负责人。 |
| R05 **High** · [S 15、20](../design/SCENE_SYSTEM.md#L15)、[D 14、23](../design/SCENE_DATA_CONTRACT.md#L14)、[C 14–20](../design/SCENE_COMMAND_CONTRACT.md#L14) | S0610–21、S0811/14/16–19、S0210。C05 的快照物件已迁出。活体、嵌套容器、在途、定时事件、权限继承与外边的可迁移/阻塞规则欠定。仅有 Scene tombstone，无法据此解析被删 Region/Location 的历史。恢复同一身份时没有单列身份索引与 tombstone 并存规则。 | 制定按对象类型及操作的依赖处置表，公共历史新增恢复事件，身份不得重新分配。活体或外部所有物不能静默销毁、复制或拽回；恢复预览和确认比较同一依赖版本。验证拆分合并继承、容器跨场景、迁出实体、重入旧分支及取消迁移不改任何权威记录。 | SCENE/ENTITY/PERSISTENCE/COGNITION，P0 边界、P2 身份、P5 生命周期、P6 恢复。**需负责人明确**活体归档策略和允许主动迁回的授权；状态机、历史和原子性属工程。 |
| R06 **High** · [C 4、25](../design/SCENE_COMMAND_CONTRACT.md#L4)、[D 25](../design/SCENE_DATA_CONTRACT.md#L25)、[J 21–24](../../contracts/scene.schema.json#L21-L24)、[地图命令 32](../design/MAP_COMMAND_CONTRACT.md#L32) | S0809–11、S1005/6/15/16。回执候选用 `generation`，地图用 `world_generation`；拒绝字段地图为 `error_code`，候选为 `code`。注册表非创建写版本只是建议。C01 在 Node 将 2⁵³ 与 2⁵³+1 解析成相同数；场景 Schema 接受这些整数。代码可能误用地图 revision、错误拒绝无关改变或放过 ABA/过期修改。 | 给出同一信封的成功/拒绝/异步夹具及互通适配，绑定 principal/actor、世代和规范化请求；明确服务端重算受影响写集和读依赖，注册表写入必须有独立比较/锁。定义安全整数界或有界规范字符串，Python/JS 双端可无损比较。旧世代拒绝发生在查回执之前；并发改无关场景可通过，引用变动、漏填版本及主体不符应拒绝。 | ACTION/SCENE/MAP/通信 ADR/PERSISTENCE，P0 定逻辑契约，P1 信封，P2 联验。工程。 |
| R07 **Blocker** · [C 23–25](../design/SCENE_COMMAND_CONTRACT.md#L23-L25)、[S 17、22](../design/SCENE_SYSTEM.md#L17)、[A 6–14、20–24](SCENE_ACCEPTANCE.md#L6-L24) | S0406、S0717/18/21、S0914/18/20、S1009–11。P2 开始有角色图/预取/错误与回执用例，G-S04 的隔离到 P3 才成门。C06 两个同可见结果的世界通过全局版本可区分。隐藏 ID、计数、路径代价、ETag/304、预加载和旧成功回执都可形成类似支路；后台观察若共享缓存还可能生成虚假认知。 | P2 真实接口前加最小安全门，或在 G-S04 通过前用无私密合成封闭路径且拒绝角色查询。视图绑定 principal、授权版本和可见数据，区分后台身份与缓存，回执先验世代再复核全部输出字段。配对世界差分检查状态码、响应、元数据、预取、错误、路径代价、撤权前后及旧回执；后台读不产生玩家事件。按威胁模型验证可观察计时，不以单次网络观察下结论。 | RULES/PERCEPTION/SCENE/应用接口，P0 定最低边界，P2 上线前最低门，P3 完整。工程。 |
| R08 **High** · [D 13、18](../design/SCENE_DATA_CONTRACT.md#L13-L18)、[J 366–493](../../contracts/scene.schema.json#L366-L493) | S0304–10、S0313–16、S0802、S1021。Schema 有 `lifetime_rule_ref`，数据表漏列。允许 conditional+null、permanent+consumed、纯空白 ID；全局悬空和同 ID 也过 L1，本来需要 L3。若用结构验证准入，运行图可非法。 | 字段表与 Schema 同步；用状态转换表区分 L1/L2 字段条件和 L3 外部引用。凡具决定性规则即按表拒绝，待定状态延续采用拒绝默认。接口明确所有状态写入经过 L2/L3；要求路径定位、首次失败无副作用，相同报文受同级验证。 | SCENE/MAP/RULES/PERSISTENCE，P0 修订，P2 联合验收。工程；若需新增通行语义送负责人。 |
| R09 **Medium** · [S 13](../design/SCENE_SYSTEM.md#L13)、[D 20、22](../design/SCENE_DATA_CONTRACT.md#L20-L22)、[A 24–26](SCENE_ACCEPTANCE.md#L24-L26) | S0501–18、S1017、W-007–010/021。停机禁补算已明确。有效世界时间、暂停中必须停止何种调度、有效时段内延迟结算、投递重试及自然校正的各自时钟缺独立断言。误接时钟会触发重复行动或模型调用。 | 假时钟逐一测试客户端关闭、休眠唤醒、世界暂停、宿主停机、在有效世界时间延迟和历史事件重投。检查默认 3× 可配置且不改变模型频率，免费接口故障仅规则/等待/继续既定动作，零付费回退；对自然校正记录白名单、上限、审计且不产生经历。 | TIME/ACTION/COGNITION，P0 时钟矩阵、P2/P3/P6 分期。工程；白名单、上限由世界时间设计确认。 |
| R10 **High** · [C 5](../design/SCENE_COMMAND_CONTRACT.md#L5)、[D 21–23](../design/SCENE_DATA_CONTRACT.md#L21-L23)、[世界 §8](../design/WORLD_ARCHITECTURE.md#8-世界连续性) | S0418、S0617–21、S0811–20、S0909–22、S1012–14。稳定 event_id 去重缺跨世界/时间线、消费角色和副作用域。未定撤权前后交付、确认时序、认知库和人格文件检查点。消费者提交后但确认前崩溃可产生重写经历，关闭消费者不等于发生缺失。 | 规定投递身份和版本/游标，认知写入与本地 inbox 原子或使用可恢复的确定性阶段。过滤后再形成真实经历；区别直接观察、知道线索、未见、确认移走/毁坏，禁止合成情绪或重置人格。用提交前后失效、重投、分支与撤权及人格哈希不合验收；联合 manifest 不匹配拒绝切换。 | PERSISTENCE/COGNITION/PERCEPTION，P0 边界、P2 outbox、P3 替身消费、P4 检查点、P6 恢复。工程；告知遵从 W-041。 |
| R11 **Medium** · [A 6–14、38–41](SCENE_ACCEPTANCE.md#L6-L14)、[地图命令 50–53](../design/MAP_COMMAND_CONTRACT.md#L50-L53) | S1018–22、S0621–22。G-S05 用删场景观察验证，但正式删除是 P5。未说明 P3 用合成已删状态，若以 P5 实现当 P3 前置会成环。G-S08 “完整局部/分支”未区分局部完整与全世界联合恢复。 | 用 P3 合成 tombstone 验真实可观察缺失，P5 后重新跑正式入口。分列完整、局部、分支及拒绝/回退。各 gate 明确输入、负责方、产物和阻塞对象。M07–10 时限按 §8 对表。 | SCENE/QA/PERSISTENCE/TIME，P0 修订、P2–P6 执行。工程。 |
| R12 **Medium** · [A 18–39](SCENE_ACCEPTANCE.md#L18-L39)、[决策 69、75](../design/SCENE_DECISIONS.md#L69-L75) | S0410/16、S1001–17。S0416 无登记，SC-05 未覆盖沿途交互的真实道路，SC-20 范围大于其操作与断言。部分失效、并发与安全组合没有失败后状态断言。 | 将矩阵 O/B 各行变成具体负例，补图通但格不可达、真实道路可互动、不可在途中互动、源/目标与授权变更、并发和回滚的可观测不变量。为 SC-20 分开最低合约与后续实现验收。 | QA/SCENE/ACTION/PERCEPTION，P0 设计，P2/P3 先行。工程。 |
| R13 **High** · [S 8、11](../design/SCENE_SYSTEM.md#L8)、[C 10、21](../design/SCENE_COMMAND_CONTRACT.md#L10-L21)、[D 18、20](../design/SCENE_DATA_CONTRACT.md#L18-L20) | S0304–10、S0412–15。候选有成功消耗或在途预承诺两个表述；未规定取消、到期、门关和双向配对状态是否共享。两个异步行动可同时接受一次性入口后各自占用目标资源，直至确认才发现冲突。 | 定义边级/配对消耗域、预承诺凭证、有效区间和比较时点，命令重试不重新分配；到达或取消一起提交消耗、预留和回执。并发不同角色、相同命令、不同请求同一 ID、门关、暂停、到期边界、崩溃/重启及客户端失败各测试结果。 | ACTION/SCENE/TIME/PERSISTENCE，P0 定策略、P2 验收。**需负责人明确**通道过期是否尊重已承诺的行程和双向是否共享一次性配额。 |
| R14 **Medium** · [S 15、17](../design/SCENE_SYSTEM.md#L15-L17)、[C 4、23](../design/SCENE_COMMAND_CONTRACT.md#L23)、[A 30–31](SCENE_ACCEPTANCE.md#L30-L31) | S0602、S0701–22。大小创造自由与六权、代理期限、上级约束、门物理规则和社会违规交叉，缺可比默认权限和拒绝优先表。相同游戏能力容易被误当真实后台权。 | 给出五类主体×动作×对象×六权的最小默认矩阵，区分身份、能力、授权和物理合法性，默认拒绝转授扩大。用同场景同建设动作对比创造者/0/玩家，断言虚拟社会违规可发生但无工程越权，撤权不搬迁实体，拒绝事件只记录授权内容。 | RULES/SCENE/CONSTRUCTION，P0 最小策略，P1 基础拒权，P5 建设。S0602 保持；默认额度或权限升降由负责人确认。 |
| R15 **Medium** · [S 6、11、15、19](../design/SCENE_SYSTEM.md#L6)、[D 11–16](../design/SCENE_DATA_CONTRACT.md#L11-L16)、[A 18、22](SCENE_ACCEPTANCE.md#L18) | S0102/4–7、S0209、S0410/16、S0611、S0803/6。通用场景组件、规划与注册失败边界、合法空场景、导航与渲染/地理图分层、来源只读及环境继承未形成可执行断言。 | 给出最小合法空注册记录、无家具但有落点、无合法地块不可通行、行进需要真实场景、模板变更不重置、同名不同 ID、环境多级覆盖、未注册组件和改造引用负例。验证失败创建不出现可交互场景。 | SCENE/MAP/ENTITY/QA，P0 断言、P2 基本创建、P5 改造。工程。 |
| R16 **Low** · [J 564](../../contracts/scene.schema.json#L564) | S1021/22。候选 `git diff --check` 退出 2，报告末尾多空行；无结构验证影响。 | 候选后续修订收敛末尾空行，重跑 diff 检查。 | SCENE 文档维护，P0。工程。 |

## 6. 九类已登记一致性问题复核

| 候选自查事项 | 独立复核 |
| --- | --- |
| 1. 四级归属与秘境迁移 | 单父级树与空间分组可以并存。无候选的删除语义、弱连通内有向退出及管理根的持久标识未闭合。C02/C03 支持 R01/R02。 |
| 2. 模板与运行 Portal 权威 | 场景注册表单一运行权威成立于设计意图；现有地图导出仍需具体只读投影及校验，Tiled 绑定也必须明确。R04/R08。 |
| 3. 在途恢复锚点 | C04 证明只有历史坐标不能保障取消。跨场景协议必须保护源权利，地图单步规则保持。R03/R13。 |
| 4. 权限与社会违规 | 根本、物理、社会限制区分明确；六权独立及父级撤销、转授、私域授权需可判定案例。R07/R14。 |
| 5. 后台观察隔离 | 创造者后台而非玩家身份；权限视图、回执与缓存共享的可观察差异需进入 P2 门。C06 支持 R07。 |
| 6. 精确版本依赖 | 有分域文字，缺与地图同名信封、精度和写集契约。C01 支持 R06。 |
| 7. 休眠与停机 | 未发现恢复完整离线行动补算队列的条款。仍需时钟分离及免费替身故障、角色热度与唤醒测试。R09。 |
| 8. 历史 ID 与同身份恢复 | 恢复原身份不等同把 ID 给新对象，原则兼容。历史删除索引、实体迁出冲突与被删父级引用未闭合。C05 支持 R05。 |
| 9. 跨库事件去重 | 稳定 event_id、outbox 与禁止虚构经历已写明。接收去重与人格文件一致性、撤权与分支需要补齐。R10。 |

## 7. Schema 与反例实测

环境为 Linux，Python 3.12.14、jsonschema 4.26.0、SQLite 3.53.1、Node v24.22.3。Python 用本地 jsonschema 元规范及 JSON Pointer 解析，各探针均离线执行。SQLite 反例仅使用内存库。

| 实际执行命令 | 退出状态和观测 |
| --- | --- |
| `gh api repos/EugeneGao-nju/Autolife--game_version/pulls/4`（以 `--jq` 选取状态和两个 SHA）；`gh pr diff 4 --name-only` | 各 0；开放、目标与两个 SHA 均吻合，七文件。 |
| `git merge-base b188492 624e382`；`git diff --name-status b188492..624e382` | 各 0；同一基点、七文件均为新增。 |
| `git diff --check b188492..624e382` | 2；`contracts/scene.schema.json:564: new blank line at EOF.`，原候选基线保留。 |
| `python3 .work/scene-review-001/probe.py > .work/scene-review-001/probe.log` | 0；JSON 解析、Draft 2020-12 元规范、9 个不同内部引用、4 正例、18 结构反例、11 个 L1 接受的观测、6 个反例断言全部符合预期。 |
| `python3 .work/scene-review-001/build_matrix.py` | 0；180 行独立审查，180 个唯一 ID，10 组数量正确、候选仅登记 179 个。 |
| `git diff --cached --check` | 0；审查提交只含报告与追踪矩阵。 |

结构正例接受了同名场景、int32 两端点、空注册表、无入边的休眠归档场景及带规则引用的周期 Portal。结构反例包括格式版本、根及嵌套附加字段、缺少世代或落点、非法枚举、坐标 int32 上下界、非整数、布尔、非零 z、多余维度、负时长与修订号、活跃归档、临时边缺规则、完全重复记录和空秘境成员。错误样例如 `portals/0/source_anchor/0 → maximum` 与 `scenes/1/runtime → const`。

| L1 接受的夹具 | 后续层责任 |
| --- | --- |
| 同一 scene_id 不同名字、悬空父级、共享地图实例、归档仍可入、悬空配对与出生点、活体和删除标识同 ID、秘境指向普通位置并含悬空成员 | L3 核验稳定键及跨记录、跨地图引用；同 ID 的恢复历史与活跃身份索引须有明确分层。 `uniqueItems` 只按整条相等检查。 |
| conditional+null、permanent+consumed、纯空白 ID | L2 或增强 L1 的字段条件。永久边与 consumed 是否允许需状态机明示，并据此确定反例预期。 |
| 超出 JS 安全整数的 revision | 明确表示约束及跨语言协议。结构接受与运行比较的风险由 C01 复现。 |

| 反例 | 输入与观测 | 证据范围 |
| --- | --- | --- |
| C01 精确版本 | `node -p "JSON.parse('9007199254740992') === JSON.parse('9007199254740993')"` 返回 `true`；Schema 接受后一整数。 | 实际 Node 数值表示与 Schema 准入。 |
| C02 有向秘境 | O→A、A→B、A→O；可从 O 到 B，B 的可达闭包不含 O。 | 有向图参考断言，未模拟场内碰撞。 |
| C03 入口过期 | O⇄A；A 内有人时同时移除两条边，A 无可返回路径。 | 过期前后图快照参考断言，未实现时间调度。 |
| C04 返回锚点 | SQLite 权威占用以 cell 主键、actor 唯一，释放 src 后 second actor 占入，取消回插触发 `sqlite3.IntegrityError`。 | 实际 SQLite 唯一约束，模拟一种不安全协议。 |
| C05 局部恢复 | 快照的 box 在 A，当前唯一 box 在 B；相同身份但归属不同。 | 合成冲突检测断言，未运行保存/恢复程序。 |
| C06 信息推断 | 相同可见结果 `[]`，无权变更令 `registry_revision` 从 12 变 13；序列化前响应已可区分。 | 合成对照，未测真实 API、网络计时或缓存。 |

## 8. 跨模块依赖与验收缺口

| 门 | 负责方与前置 | 必须能判定的退出条件 |
| --- | --- | --- |
| G-S01 / M07、M09 | MAP、ENTITY、SCENE；P1 单步占用与地图引用，P2 场景边解析 | 坏锚点、归档目标、门锁与目标无地面应以完整回滚拒绝。图通但格路断也不可走。T13/T14/T37。 |
| G-S02 / M10 | ACTION、RULES；P1 可信身份和基础权限，继承地图门 | 伪造 actor、转授权扩大、绕根本法则均无写入。P2 真实查询另依赖最小读隔离门。 |
| G-S03 / M07–09 | ACTION、TIME、SCENE、ENTITY、PERSISTENCE；先 G-S01/02，P2 基础恢复先于 P3 | 并发抢源/目标、一次性消费、目标/源被删、回执丢失、断线及重启每个阶段都保持单一权威归属。 |
| G-S04 / M10 | PERCEPTION、RULES；P2 最低读门，P3 依赖可信视图、角色独立知识 | 两个授权可视结果相同的世界对角色具有同样公开观测；撤权后旧回执、ETag、路径和预载也须通过差分检查。 |
| G-S05 / M09 | PERCEPTION、COGNITION；P3 合成历史标识，P5 跑正式删除端到端 | 未看见、失去可达、真实确认消失、传闻是不同事实；仅真实且授权观察产生经历。 |
| G-S06 / M08 | PERSISTENCE、COGNITION；P4 联合检查点，P2/P3 提供稳定 outbox/inbox | 注入世代、游标、人格哈希、消费确认失配，快照不发布或恢复安全回退，P5 不绕过。 |
| G-S07 / M09、M10 | SCENE、MAP、ENTITY、ACTION、CONSTRUCTION、RULES；P5，依赖 G-S03/04/06 | 受影响范围与依赖写集完整，任何生命周期改造后无悬空、重复入口或困住活体；动态建设共用审计与授权。 |
| G-S08 / M08 | PERSISTENCE、TIME 及 COGNITION；P6，依赖 G-S06 与各模式的冻结契约 | 完整联合恢复、局部新事件、独立分支三个写集分别验证；失败保留旧状态，旧世代命令/回执拒绝，分支不自动合并。 |

另需对 Tiled F24/F25/F26 提供 Portal 引用的支持、归一及明确拒绝夹具，用既有编译矩阵完成发布判断。场景候选无需把全部地图编译变成 P0 运行实现。身份、角色感知、行动、地图与持久化接口可用合成替身先给出依赖断言，不要求 P3 的认知服务或 P5 的动态破坏操作在 P2 就绪。

## 9. 负责人待决事项

1. R01/R02 确认无候选位置时的删除结果与等待期限、普通秘境出口承诺、获准封闭条件，以及随机入口频率与数量。保持 S0210 的随机可达设计。
2. R05 确认归档含活体时哪些处置可选，何种授权允许局部恢复迁回活体或共享容器。
3. R13 确认到期前获准的行程能否在到期后提交、双向是否共享一次性配额。
4. R14 确认最小默认创建能力及转授权政策，同时保留 S0602 的三者相对自由度；任何工程权限单独授权。
5. R09 将自然校正白名单和上限交时间设计确认。R03 若选改变地图已冻结的持续占用规则，另行提请负责人。严格保留已确认语义的工程补足可由模块负责人完成。

## 10. 建议修订顺序

1. P0 先解决 R01、R03、R07，锁定世界/场景/行动/感知各自的必守不变量。
2. 对齐 R02、R04、R06、R08、R13 的记录、引用、命令及事务，用同一批合成数据补正反例。
3. 并行收口生命周期、时间与认知边界 R05、R09、R10、R14、R15。
4. 补 R11、R12 的阶段门、负例与 180 项追踪，修复 R16 文本格式。提交新候选再复审，由负责人决定是否冻结。

## 11. 尚未验证

正式 Scene Registry、L2/L3 验证器、命令端点、真实权限视图、数据库事务崩溃恢复、多角色在线、客户端断线后状态同步及长时间运行仍待实现或联验。未验证 Tiled 的真实场景编译导出、实际设备、定时与性能、联合快照、跨真实数据库投递或认知效果。未触及真实存档、人格、私有认知数据或真实模型 API。原型结果与本次离线断言不能替代 P1–P6 的工程验收。

## 12. 变更及交付

仅新增本报告及 [追踪矩阵](SCENE_DECISION_TRACEABILITY.md) 至独立分支 `docs/p0-scene-review`。审查分支以固定候选为父，独立 PR 以 `docs/p0-scene-system` 为目标，使差异只含审查交付。原 PR #4、候选自查记录、上位规则、Schema 和原型均保持。离线验证工作目录在仓库忽略项 `.work/scene-review-001/`，未纳入提交。提交 SHA、PR 链接和最终工作区状态由交付时的 Git/GitHub 校验给出。

<details>
<summary>离线结构与反例探针原文</summary>

将下段保存为仓库忽略目录 `.work/scene-review-001/probe.py`，从仓库根执行 §7 命令。依赖为本地 Python 的 jsonschema 和 Node，数据均在脚本内生成。

```python
import copy
import json
import sqlite3
import subprocess
from importlib.metadata import version
from pathlib import Path

from jsonschema import Draft202012Validator

schema = json.loads(Path("contracts/scene.schema.json").read_text())
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
refs = []


def inspect(v):
    if isinstance(v, dict):
        if "$ref" in v:
            target = schema
            for step in v["$ref"].split("/")[1:]:
                target = target[step.replace("~1", "/").replace("~0", "~")]
            assert isinstance(target, dict)
            refs.append(v["$ref"])
        for value in v.values():
            inspect(value)
    elif isinstance(v, list):
        for value in v:
            inspect(value)


inspect(schema)
print("META OK", "refs", len(refs), "distinct",len(set(refs)), "jsonschema",version("jsonschema"))
scene = dict(scene_id="A",location_id="L",map_instance_id="map-a",name="same",
             shape="indoor",tags=[],origin="initial",existence="existing",runtime="active",
             scene_revision=0,policy_ref=None,environment_ref=None)
portal = dict(portal_id="p",source_scene_id="A",source_anchor=[-2147483648,2147483647,0],
              target_scene_id="B",target_spawn_id="s",type="door",trigger="step",lifetime="permanent",
              status="enabled",hidden=True,paired_portal_id=None,edge_id=None,condition_ref=None,
              lifetime_rule_ref=None,traversal_duration=0,revision=0)
registry = dict(schema_version=1,world_id="w",timeline_id="t",world_generation="g",registry_revision=0,
                regions=[dict(region_id="R",name="same",kind="normal")],
                locations=[dict(location_id="L",region_id="R",name="same",kind="normal")],
                scenes=[scene, scene|dict(scene_id="B",map_instance_id="map-b")],
                groups=[],portals=[portal],tombstones=[],realms=[])
counts = {k:0 for k in ("POS", "NEG", "SEM")}
def check(group,label,mutate,valid=True):
    value=copy.deepcopy(registry)
    mutate(value)
    errors=list(validator.iter_errors(value))
    assert (not errors)==valid, (label,errors)
    counts[group]+=1
    first=errors[0] if errors else None
    print(group,label, " -> ", (list(first.absolute_path),first.validator,first.message) if first else "accepted")

check("POS","same names and int32 extrema",lambda d:None)
check("POS","empty registry",lambda d:[d[k].clear() for k in ("regions","locations","portals","scenes")])
check("POS","archived dormant with no portal",lambda d:(d["scenes"][1].update(existence="archived",runtime="dormant"),d["portals"].clear()))
check("POS","timed rule specified",lambda d:d["portals"][0].update(lifetime="periodic",lifetime_rule_ref="clock"))
for label,mutate in [
    ("wrong schema version",lambda d:d.update(schema_version=2)),
    ("invalid root key",lambda d:d.update(privileged=True)),
    ("missing root generation",lambda d:d.pop("world_generation")),
    ("missing portal field",lambda d:d["portals"][0].pop("target_spawn_id")),
    ("unknown trigger",lambda d:d["portals"][0].update(trigger="manual_unknown")),
    ("int32 overflow",lambda d:d["portals"][0].update(source_anchor=[2147483648,0,0])),
    ("int32 underflow",lambda d:d["portals"][0].update(source_anchor=[-2147483649,0,0])),
    ("noninteger",lambda d:d["portals"][0].update(source_anchor=[.5,0,0])),
    ("boolean coordinate",lambda d:d["portals"][0].update(source_anchor=[True,0,0])),
    ("z != 0",lambda d:d["portals"][0].update(source_anchor=[0,0,1])),
    ("unexpected coordinate component",lambda d:d["portals"][0].update(source_anchor=[0,0,0,0])),
    ("negative duration",lambda d:d["portals"][0].update(traversal_duration=-1)),
    ("negative revision",lambda d:d.update(registry_revision=-1)),
    ("archived active",lambda d:d["scenes"][1].update(existence="archived")),
    ("missing lifetime rule",lambda d:d["portals"][0].update(lifetime="temporary")),
    ("repeated exact row",lambda d:d["scenes"].append(d["scenes"][0])),
    ("unrecognized nested field",lambda d:d["scenes"][0].update(credentials="synthetic")),
    ("empty realm membership",lambda d:d["realms"].append(dict(realm_id="r",location_id="L",scene_ids=[],exit_policy_ref="e",generation_event_id="ev"))),
]:
    check("NEG",label,mutate,False)
for label,mutate in [
    ("duplicate stable ID with changed name",lambda d:d["scenes"].append(scene|{"name":"different"})),
    ("orphan parent",lambda d:d["locations"][0].update(region_id="missing")),
    ("shared map instance",lambda d:d["scenes"][1].update(map_instance_id="map-a")),
    ("enabled portal to archived scene",lambda d:d["scenes"][1].update(existence="archived",runtime="dormant")),
    ("dangling portal pair and spawn",lambda d:d["portals"][0].update(paired_portal_id="missing",target_spawn_id="missing")),
    ("conditional with null criterion",lambda d:d["portals"][0].update(trigger="conditional")),
    ("permanent and consumed",lambda d:d["portals"][0].update(status="consumed")),
    ("live identity also tombstoned",lambda d:d["tombstones"].append(dict(scene_id="A",last_known_name="old",deleted_event_id="ev",successor_scene_ids=[],archive_ref=None))),
    ("realm points to normal location and nonmember scene",lambda d:d["realms"].append(dict(realm_id="r",location_id="L",scene_ids=["missing"],exit_policy_ref="e",generation_event_id="ev"))),
    ("revision above safe JS range",lambda d:d.update(registry_revision=2**53+1)),
    ("blank whitespace stable ID",lambda d:d["scenes"][0].update(scene_id=" ")),
]:
    check("SEM",label,mutate)

print("COUNTS",counts)
js = subprocess.check_output(["node", "-p", "JSON.parse('9007199254740992') === JSON.parse('9007199254740993')"],text=True).strip()
assert js=="true"
print("C01 distinct valid revisions collapse in Node")

def reachable(edges,start):
    pending=[start]
    seen=set()
    while pending:
        point=pending.pop()
        if point in seen:
            continue
        seen.add(point)
        pending.extend(b for a,b in edges if a==point)
    return seen

edges = [("Outside","A"),("A","B"),("A","Outside")]
assert "Outside" in reachable(edges,"A") and "Outside" not in reachable(edges,"B")
print("C02 weak realm A→B with exit A→Outside strands entrant at B")
temporary = [("Outside", "A"), ("A", "Outside")]
assert "Outside" in reachable(temporary, "A")
assert "Outside" not in reachable([], "A")  # both edges expired while actor is inside
print("C03 expiration of only entrance/return leaves an occupied isolated scene")
assert len(reachable([("A","B")],"A"))==2 and len(reachable([("A","B")],"B"))==1

with sqlite3.connect(":memory:") as db:
    db.execute("CREATE TABLE occupancy(cell TEXT PRIMARY KEY, actor TEXT UNIQUE)")
    db.execute("INSERT INTO occupancy VALUES('src','agent')")
    db.execute("DELETE FROM occupancy WHERE actor='agent'")      # free source on becoming in transit
    db.execute("INSERT INTO occupancy VALUES('src','other')")   # valid competing move under that interpretation
    try:
        db.execute("INSERT INTO occupancy VALUES('src','agent')")  # later cancellation
    except sqlite3.IntegrityError:
        print("C04 unprotected source return cannot restore uniquely occupied position")
    else:
        raise AssertionError("expected return conflict")

snapshot={"entity_id":"box","scene":"A"}
live={"entity_id":"box","scene":"B"}
assert snapshot["entity_id"]==live["entity_id"] and snapshot["scene"]!=live["scene"]
print("C05 local restore requires conflict handling for a moved entity")

# Synthetic public response model: independently filtered response still leaks a global revision.
visible_without_change={"result":[],"registry_revision":12}
visible_hidden_change={"result":[],"registry_revision":13}
assert visible_without_change["result"]==visible_hidden_change["result"]
assert visible_without_change!=visible_hidden_change
print("C06 revision change can distinguish worlds with identical visible projections")
print("PASS offline structural checks and counterexample assertions (no engine)")
```

</details>
