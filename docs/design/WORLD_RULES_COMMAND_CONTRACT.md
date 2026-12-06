# WORLD_RULES 命令与逻辑接口契约（P0 候选）

- 版本：0.2.0
- 状态：逻辑需求候选，待负责人及依赖系统确认；非 HTTP/API 实现契约
- 依据：WORLD_RULES.md、SCENE_COMMAND_CONTRACT.md、MAP_COMMAND_CONTRACT.md

## 1. 边界

本文件定义 WORLD_RULES 需要提供/消费的逻辑能力，不决定 URL、HTTP 方法、传输协议、数据库访问或具体语言类型。认证身份由应用/认证边界提供；WORLD_RULES 不信任客户端或模型自报身份。ACTION 负责行动生命周期和执行，WORLD_RULES 负责规则判定。

## 2. 权威操作与公开投影

| 逻辑操作 | 调用及条件 | 结果 |
|---|---|---|
| resolve_applicable_rules / evaluate_action | 可信协调器，以全量权威事实、规范化动作、目标、scope 及有效序位求值 | 内部判定及证据，缺必要事实失败关闭 |
| validate_rule_proposal / validate_restriction / check_rule_change_impact | 可信治理协调器，以已提交基准、旧新作用域及完整依赖闭包验证 | 候选兼容性、授权、影响、承诺及迁移证据 |
| request_rule_activation / suspend_or_revoke_rule | 当前获准的治理协调器，复核批准及候选差异，按 WORLD_RULES §10 统一可见切换 | 接受、拒绝及权威结果分别记录 |
| project_rule_view / project_receipt | 当前获授权调用方，按 G-S04A/B、世代和资源用途投影 | 可见正文、状态、诊断、公开版本、游标和资源 |
| get_rule_audit | 单独授权的可信审计服务 | 最小必要内部依据，后台无角色副作用 |

## 3. 提交、幂等及返回次序

1. 认证可信主体，验证 world/timeline/generation 和身份绑定，规范化请求，再查该范围内的幂等回执。同 ID 异内容拒绝，旧回执输出仍查当前读取权限。
2. 绑定当前权限、开放状态、目标/作用域、完整 HARD/NORMATIVE 判定及实际正负依赖。ACTION/PERSISTENCE 在权威写入提交点重算或以可证明等效屏障确认，包括空域首次插入、撤权、成员变动、空间归属和有效边界。
3. 新动作应用当前准入；先前有效事件按 SCENE D13 相应前态和 X1 结算。影响既有保障的变更按 WORLD_RULES §10.4 联合验证或迁移。
4. 规则变更按 §10.5 在统一逻辑可见点提交，Outbox 仅投递已提交事实。确认的提交重试只取权威回执。提交结果未知先查询并关闭受影响域。
   - 条件性激活到达预定序位时，依据 D13 已应用所有更早条目后的前态复核。若同刻更早的授权到期或撤销已使批准无效，按该排期稳定事件 ID 和原命令标识提交唯一拒绝终态。候选维持未生效，规则、既有保障和已完成事实保留。
   - 拒绝终态、事件已结算及去重记录、拒绝回执、历史、适用的 Outbox 记录与持久结算水位在同一 X1 权威事务中提交。水位只推进至该事件序位，前序未完成或拒绝提交失败时保持原水位并阻断越序。提交结果未知时保持受影响域关闭，查询权威结果后再决定是否在原序位重试。已提交的拒绝按原标识幂等重放并经当前读取授权投影。重新提案须走新身份和合法未来序位。
5. 判定可为 ALLOW、DENY、REQUIRE_CONDITIONS、CONFLICT、INDETERMINATE、DEPENDENCY_UNAVAILABLE。ALLOW 和 accepted 都不能代表终态成功。返回前做当前授权投影。拒绝及缓存路径仍须经过同样检查。保留冻结地图 expected_revision、结构注册表前置及 SCENE 分域依赖语义。

## 4. 统一入口

下表所有入口先经可信上下文和操作许可，必要依赖或阶段门缺失时关闭。等效别名须规范化为同一操作，调用路径不得改变语义。写入按 §3，外部输出统一取授权投影。

| 入口 | 可信来源及操作许可 | 门和权威验证 | 输出 |
|---|---|---|---|
| 普通角色行动 | 认证会话，ENTITY 主体、独立动作及目标权 | G-S02/M07，提交点全量校验 | 当前角色 |
| 模型及网页提案 | 经适配器送入可信协调器，文本只给意图，本人独立权限 | G-S02，认知输出另过 G-S04B/G-S05，ACTION 实际提交 | 获准角色反馈 |
| 规则创建、激活、暂停、恢复、撤销 | 认证治理主体，各操作、前后域及独立批准 | G-S02、WR-J1/J2，生效点复核 | 按当前权利看候选或结果 |
| 批量导入及迁移 | 可信导入服务及实际治理授权，全批验证 | G-S02/G-S03，动态迁移 G-S07，切换点无部分导入 | 授权批次报告 |
| 后台管理 | 独立认证后台角色，逐操作及用途授权 | G-S02/M10，写与角色入口同权威门 | 独立后台或审计投影 |
| 自动映射和定时任务 | 可信服务、来源和目标授权或已验证的 TIME 排期 | G-S02/G-S03，映射另过 G-S04B/WR-J5，按有效序 | 当前获准收件者 |
| 强制动作、别名建设 | ACTION 可信协调及受控来源权限，规范化同类操作 | G-S02/M07/M09/M10，动态建设 G-S07，特殊能力 WR-J5 | 与普通入口相同授权语义 |
| 恢复及重新绑定 | 可信恢复治理和当前管理权 | M08/G-S03/06/08，联合验证后恢复，新世代重绑定 | 授权恢复回执 |
| 资源取回、规则查询及旧回执 | 当前可信读取主体及 scope | G-S04A，认知路径 G-S04B；授权及世代先于条件命中 | 公开投影或独立审计 |

## 5. 依赖接口需求

| ID | 系统 | 需要提供/确认 |
|---|---|---|
| WR-I01 | ACTION | 提案格式、执行前/提交前验证点、回执绑定和幂等 |
| WR-I02 | ENTITY/认证 | 可信主体、身体、对象和授权引用 |
| WR-I03 | MAP | 格位、碰撞、占用、物理合法性查询 |
| WR-I04 | SCENE | 空间归属、稳定 scope、场景规则变化事件 |
| WR-I05 | TIME | 权威世界时间、暂停/停机、到期和时间版本 |
| WR-I06 | PERCEPTION | 观察/可见范围和角色知识授权 |
| WR-I07 | PERSISTENCE | 规则版本持久化、检查点、恢复及时间线隔离 |
| WR-I08 | CONSTRUCTION | 蓝图、建设资源、容量和提交结果 |
| WR-I09 | SOCIETY | 组织、成员、制度和社会后果 |
| WR-I10 | COGNITION | 规则提案来源、认知反馈及非亲历标记 |
| WR-I11 | APPLICATION | 认证入口、请求上下文、错误过滤和传输契约 |

## 6. 错误分类（逻辑）

建议复用并扩展项目现有错误分类，不在 P0 固定最终传输错误码：
- INVALID_RULE_PROPOSAL
- UNKNOWN_RULE_TYPE
- INVALID_SCOPE
- FORBIDDEN_RULE_CHANGE
- PARENT_CONSTRAINT_VIOLATION
- RULE_CONFLICT
- RULE_DEPENDENCY_UNAVAILABLE
- STALE_RULE_VERSION
- STALE_AUTHORIZATION
- INDETERMINATE_RULE
- CHANGE_IMPACT_UNRESOLVED

实际对外错误码由应用/ACTION 与现有 MAP/SCENE 契约协调，不能向未授权调用者暴露隐藏规则细节。

## 7. 最后交付授权（联合候选，WR-I06/I07/I10/I11）

RULES 对可信主体、来源与字段、用途、作用域、当前线/世代及有效序位出具内部当前判定。PERSISTENCE_SYSTEM §3 DELIVERY-FENCE/1 为共同释放和接管条款。Runtime 排序撤权/到期、世代、接管；实际输出/写入端持当前围栏验证资格直到不可逆点。排队、缓冲、预签和锁释放不是交付。接管先隔断旧端再核对原键；证据未知关闭对应释放，已合法效果仍保留。应用重新鉴权旧回执及资源，内部依据不给模型或公开回执。规则激活依旧按 §3 与 WORLD_RULES §10.4–10.5 执行。

## 8. 条件激活序位（TIME-ORDER/2）
RULES 声明确认的边界事件类型，TIME 依 TIME_DATA_CONTRACT 固定分类。硬边界类的 expiry/revoke 子序先于 conditional_activation，与接纳号无关。激活按该序位前态核验，拒绝使用原事件/命令 ID 按 §3 写 X1；从未生效的候选仍不提供唯一保障。授权到期、撤销、世代及接管与交付的排序服从 PERSISTENCE_SYSTEM §3 的 DELIVERY-FENCE/1。
