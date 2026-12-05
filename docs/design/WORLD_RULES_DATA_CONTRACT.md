# WORLD_RULES 数据语义契约（P0 候选）

- 版本：0.1.0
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
| effect | 是 | ALLOW / DENY / REQUIRE_CONDITIONS / 规范性义务等已注册结果 |
| validity | 是 | 生效/失效条件；时钟由 TIME 提供 |
| issuer_ref | 是 | 制定主体的可信身份引用 |
| authorization_ref | 条件必需 | 非固有权限的授权来源 |
| parent_rule_refs | 条件必需 | 收紧关系或明确依据的规则引用 |
| provenance | 是 | 来源、理由、提案/事件关联 |
| status | 是 | DRAFT / PROPOSED / VALIDATED / ACTIVE / SUSPENDED / REVOKED / SUPERSEDED |
| created_at | 是 | 真实审计时间，不代替世界时间 |
| effective_time_ref | 条件必需 | 权威生效时间引用 |
| change_set_ref | 条件必需 | 修改规则时指向差异和迁移说明 |

## 3. Scope 模型

Scope 至少区分：
- 空间：world / region / location / scene 稳定引用；
- 主体：单一主体、身份类型、角色组；
- 社会：组织、成员资格、关系或制度；
- 对象：实体 ID、对象类型或受控类别；
- 行为：行动类型或已注册能力。

多维 scope 组合必须明确 AND/OR 语义，禁止含糊的隐式通配。显示名称不作为身份。不存在或不可验证的引用不得被当作空限制而放行。

## 4. 版本和状态语义

- rule_id 表示规则身份；rule_version 表示不可变内容版本。
- ACTIVE 版本不得原地修改。
- 新版本通过校验后替代旧版本；旧版本仍可审计。
- SUSPENDED 表示暂时不参与允许判定，相关受保护写入按默认拒绝处理。
- REVOKED 表示不再生效，不删除历史。
- SUPERSEDED 表示被新版本替代。
- DRAFT/PROPOSED/VALIDATED 均不产生运行效力。
- 状态转换必须有主体、授权、理由、时间和审计事件。
- 世界分支/世代由 PERSISTENCE 管理，规则引用必须绑定所属时间线，不能跨分支误用。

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
- 收紧关系比较器（如适用）；
- 冲突判定语义；
- 缺失字段处理；
- 兼容/迁移策略；
- 合成正反测试夹具。

未知规则类型、未知关键字段或未注册操作符不能进入 ACTIVE。禁止规则表达式执行任意 Python、SQL、shell、脚本或模型生成代码。

## 7. 规则判定回执逻辑字段

回执应包含：
- decision_id；
- outcome：ALLOW / DENY / REQUIRE_CONDITIONS / CONFLICT / INDETERMINATE / DEPENDENCY_UNAVAILABLE；
- subject_ref、action_ref、target_refs；
- applicable_rule_refs（含版本）；
- reason_codes；
- dependency_versions；
- authorization_refs；
- evaluated_at_real 与 world_time_ref；
- correlation_id；
- expiry/recheck requirement（如适用）。

回执不是执行结果，不得包含超出请求者权限的隐藏规则详情。拒绝原因按授权视图过滤。

## 8. 版本依赖与缓存

规则判定依赖规则版本、主体授权版本、空间 scope 版本、相关实体状态版本及权威世界时间条件。仅当实际依赖变化时才需要失效；无关对象变化不应导致全局拒绝。缓存不得跨主体权限域或世界时间线共享。撤权、世代变化和规则版本变化必须使相应旧回执失效。

## 9. 校验分层（候选）

- L1：结构校验，字段、枚举、类型、必需字段。
- L2：规则语义，参数范围、操作符注册、scope 组合、条件可判定性。
- L3：授权与层级，issuer、authorization、law_level、上位约束和单调收紧。
- L4：世界关联，空间/实体/组织引用、时间线、版本及依赖。
- L5：变更影响，现有状态、在途行动、迁移计划、回滚能力。

任何层级失败均不得激活规则。通过 schema 不代表语义或运行验收通过。
