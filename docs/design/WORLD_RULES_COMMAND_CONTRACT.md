# WORLD_RULES 命令与逻辑接口契约（P0 候选）

- 版本：0.1.0
- 状态：逻辑需求候选，待负责人及依赖系统确认；非 HTTP/API 实现契约
- 依据：WORLD_RULES.md、SCENE_COMMAND_CONTRACT.md、MAP_COMMAND_CONTRACT.md

## 1. 边界

本文件定义 WORLD_RULES 需要提供/消费的逻辑能力，不决定 URL、HTTP 方法、传输协议、数据库访问或具体语言类型。认证身份由应用/认证边界提供；WORLD_RULES 不信任客户端或模型自报身份。ACTION 负责行动生命周期和执行，WORLD_RULES 负责规则判定。

## 2. 逻辑操作

| 操作 | 输入意图 | 结果 | 说明 |
|---|---|---|---|
| evaluate_action | 已认证主体、行动提案、对象、scope、依赖版本 | 判定回执 | 不执行行动 |
| validate_rule_proposal | 规则提案、制定者、授权、规则版本、影响范围 | VALID / INVALID / CONFLICT / INDETERMINATE | 草案不自动生效 |
| validate_restriction | 子规则、所有适用上级规则 | 收紧关系判定 | 无法证明则拒绝 |
| resolve_applicable_rules | 主体、行为、对象、scope、时间引用 | 适用规则版本集合 | 受授权过滤 |
| check_rule_change_impact | 候选规则版本、受影响 scope | 影响清单、阻断原因 | 不修改世界状态 |
| request_rule_activation | 已验证规则版本及批准引用 | 激活请求结果 | 最终持久化/原子切换由相关系统协调 |
| suspend_or_revoke_rule | 规则引用、授权、原因 | 状态变更提案/回执 | 保留历史，不直接删除 |
| get_rule_audit | 授权查询范围、游标 | 可见审计记录 | 不泄露后台或私人数据 |

## 3. evaluate_action 逻辑步骤

1. 校验认证上下文和主体引用。
2. 规范化行动类型、参数、对象及作用域。
3. 取得相关权威状态和版本。
4. 解析自动继承及非空间适用规则。
5. 校验能力和授权范围。
6. 校验上级限制、前置条件和资源/时间条件。
7. 检测同级冲突和未知规则类型。
8. 生成最小必要判定回执。
9. 将判定和依赖版本交给 ACTION；执行提交前按实际事务边界复核。

结果枚举：ALLOW、DENY、REQUIRE_CONDITIONS、CONFLICT、INDETERMINATE、DEPENDENCY_UNAVAILABLE。ALLOW 不表示行动成功。任何受保护写入在必要依赖不可用时失败关闭。

## 4. 一致性要求

- 判定必须绑定实际依赖的规则/授权/空间/实体/时间版本。
- ACTION 提交前若相关依赖变化，必须重新评估或按其获批的冲突策略拒绝。
- 重复请求使用调用方稳定关联 ID 去重；WORLD_RULES 不自行决定 ACTION 的幂等键格式。
- 规则变更和持久化回执须有可恢复的关联；WORLD_RULES 不直接写其他系统数据库。
- 规则激活若涉及多个权威域，须由 PERSISTENCE/应用协调事务或持久投递，不假设跨库原子事务。
- 任何回执均不能泄露未授权规则内容、隐藏空间、私人认知或后台信息。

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
