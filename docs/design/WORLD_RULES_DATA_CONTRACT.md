# WORLD_RULES 数据语义契约（P0 候选）

- 版本：0.2.0
- 状态：设计候选，待负责人审阅；不是 JSON Schema 或实现契约
- 依据：WORLD_RULES.md、WORLD_ARCHITECTURE.md、SCENE_SYSTEM v1.0.0

## 1. 目的与边界

定义规则对象必须表达的语义字段、版本和引用关系。本文不决定数据库表、序列化格式、Python 类型或其他系统权威字段。正式 schema 需在负责人批准且相关接口确认后另行制定。

## 2. 规则对象逻辑字段

| 字段 | 必需 | 语义 |
|---|---|---|
| rule_id | 是 | 全局稳定且永不复用的规则身份 |
| rule_version | 是 | 不可变规则版本；修改产生新版本 |
| law_level | 是 | ROOT / GLOBAL / LOCAL / SOCIAL |
| scope | 是 | 可解析的空间、主体、组织、对象或行为范围 |
| rule_type | 是 | 已注册的规则语义类型；未知类型拒绝生效 |
| subject_predicate | 是 | 适用主体条件 |
| action_predicate | 是 | 适用行为条件 |
| object_predicate | 是 | 适用对象条件 |
| preconditions | 是 | 可判定的前置条件，可为空数组 |
| constraints | 是 | 限制表达，可为空数组 |
| effect | 是 | HARD 登记限制或 DENY，或 NORMATIVE 义务及路径引用。ALLOW 为评估输出，旧显式 ALLOW 须按限制语义迁移复核 |
| validity | 是 | TIME 世界有效窗口，显式联动授权另登记并预检 |
| issuer_ref / authorization_ref | 是 | 可信制定者与已提交授权根路径，保留发布时的证据 |
| parent_rule_refs | 条件必需 | 显式规则引用，自动继承由适用集合解析 |
| provenance | 是 | 来源、理由、提案/事件关联 |
| status | 是 | DRAFT / PROPOSED / VALIDATED / ACTIVE / SUSPENDED / REVOKED / EXPIRED / SUPERSEDED |
| created_at | 是 | 真实审计时间，不代替世界时间 |
| effective_time_ref | 条件必需 | 权威生效时间引用 |
| change_set_ref | 条件必需 | 修改规则时指向差异和迁移说明 |

## 3. Scope 模型

以 WORLD_RULES §2 的有限合取登记各维和权威域，记录源、边、目标各角色，使用 SCENE 稳定引用、已注册类、SOCIETY 权威成员事实和 TIME 窗口。分区及联合值域是等效验证义务，物理索引待实现。未知引用失败关闭。

## 4. 版本和状态语义

同一个 (world, timeline, generation, rule_id) 只能解析到一个有效版本，ACTIVE 或保持最后保护的 SUSPENDED。定期失效按已验证的 TIME 有效边界。发布、暂停、恢复、终结各有不可变审计记录；REVOKED、EXPIRED、SUPERSEDED 不自动复活。规则有效期与管理授权期分离。收到存量旧式规则或类型版本时先在隔离状态验证并显式迁移，无法判定的保护域保持关闭。

## 5. 规则关系

至少需要表达：
- inherits_from：空间/制度适用继承关系，不等同复制规则；
- constrains：子规则对上级规则增加限制；
- conflicts_with：同级或同作用域冲突关系；
- supersedes：新版本替代旧版本；
- authorized_by：授权来源；
- applies_to：规则实际作用对象/范围。

不得以 parent_rule_refs 的存在自动证明合法收紧；必须由已注册规则类型的语义校验器验证。

## 6. 规则类型注册

规则类型必须有：
- 类型稳定 ID 和版本；
- 参数 schema；
- 可判定语义；
- 组合语义、收紧与冲突求解、所需权威字段、分区边界、缺失语义；
- 兼容和显式迁移策略，以及合成正反夹具。

未知规则类型、关键字段、运算或联合关系不能激活。首期语义见 WORLD_RULES §2。

## 7. 判定及批准证据

内部判定绑定 decision_id、world/timeline/generation、可信主体、规范化请求（含目标及 scope）、HARD/NORMATIVE 结果、全部命中及负向依赖、授权及权威版本、有效序位/重新验证条件、原因和关联 ID。正负依赖包括正常匹配和可能成为匹配的规则域、注册目录、空 scope、归属、成员、期限与暂停。外部回执按当前授权重新投影；内部全量依赖、诊断和版本仅限获准用途。公开视图及缓存独立于权威判定。

变更记录绑定旧态、候选后态和精确差异标识、两端 scope、依赖闭包、子规则重验、迁移及保障处置、基准规则/授权/验证器/信任配置版本、批准者及当次权限。授权边记录根、父边、有效区间和时钟、类别、主体/对象、scope、逐操作范围、转授及撤销状态。批准证据引用已提交根，绑定全套差异和影响计划。就绪证据绑定所有域对应的前态与完整后态。

## 8. 联合检查点及幂等

逻辑身份为 (world, timeline, generation, trusted subject, canonical request, idempotency reference)。同作用域同引用只可对应一份规范化请求。联合检查点绑定规则集合、类型、授权、验证器和信任配置、世代、实体状态、费用、时间门槛/封口/水位、应急及退出保障、历史、回执以及待投递义务。完整恢复更换世代，局部恢复追加事件，独立分支隔离。按现行冻结契约验证联合一致性，重新绑定持久合法义务，不延续旧外部凭证。X2 投递键和持久去重沿用场景契约。

## 9. 校验分层（候选）

先查结构和注册类型，再验证可判定语义、完整层级及授权图、跨领域引用与前后影响。切换时逐域验证就绪证据和当前提交条件。

任何层级失败均不得激活规则。通过 schema 不代表语义或运行验收通过。
