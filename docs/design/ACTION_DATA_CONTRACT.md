# ACTION_DATA_CONTRACT

版本 v0.1.0-proposed，状态 Proposed。逻辑记录；实体位置、占用、时钟、权限、配额、余额、场景图、人格及检查点权威由原领域持有。冻结 Schema 各版本和字段保留。

| 记录与逻辑键 | ACTION 数据与约束 |
| --- | --- |
| 意图引用 | 作用域、可信主体、来源、目标引用；原认知意图仍由认知域持有。 |
| 计划 | 作用域+plan_id，版本、意图引用、有限有序步骤、游标、重规划前身、失败策略和已提交阶段引用；并发变更比较计划版本。单计划仅一个当前顺序步骤，可产生有界替代计划。 |
| 行动定义 | action 名称与不可变版本，参数/值域、可信主体、前置、资源声明、阶段、取消/恢复策略、授权结果投影及门。旧行动固定接纳版本；不支持的版本需显式恢复处置。 |
| 行动实例 | world_id/timeline_id/world_generation/action_id，可信 actor/principal 引用、定义版本、计划步骤、接受序号、状态、阶段游标、适用依赖、领域租约/承诺/行程引用、TIME 调度引用和终态引用。仅接纳后需持久权威实例。 |
| 阶段及终态 | 行动键+阶段序号或唯一终态键，领域结果引用、有效序位、事件与回执引用。领域坐标等只用于已授权结果投影及历史，不构成当前权威副本。场景专用状态/结果与行动状态并存；ruptured 保持独立结果。 |
| 回执与防重记录 | 世界/线物理分区内的世代+可信调用身份+command_id。规范化版本、内容指纹或精确比较证据、接纳引用、当前结果/归档判别。持久回执内部数据每次重构当前授权投影。 |
| 投递义务 | (world_id,timeline_id,event_id,recipient_id,consumer_kind,effect_domain)。源事件可共用；注册、转发、待投递、Inbox、副作用、ACK、恢复、联合检查点逐键对齐。当前授权复核，撤权停止该键未交付内容，已合法记忆保留。 |

## 行动状态矩阵

| 前态 | 合法后态 | 触发及事务约束 |
| --- | --- | --- |
| PROPOSED | ACCEPTED | 接纳与回执在同一事务。拒绝返回 rejected，无已接纳行动。 |
| ACCEPTED | QUEUED、CANCELLED、FAILED | 登记可运行步骤；授权取消或合法后续拒绝走终结。 |
| QUEUED | RUNNING、WAITING、SUSPENDED、CANCELLED、FAILED | 开始前重验，在安全边界暂停/取消，争用等待。 |
| RUNNING | WAITING、SUSPENDED、SUCCEEDED、FAILED、CANCELLED | 阶段提交可保持 RUNNING 并推进游标；结算需证明唯一合法结果。 |
| WAITING | QUEUED、SUSPENDED、FAILED、CANCELLED | 资源可用后复核重排，普通超时可失败或重规划；保障按场景契约。 |
| SUSPENDED | QUEUED、FAILED、CANCELLED | 复原后重新复核；无合法恢复时仅经领域处置终结。 |
| SUCCEEDED、FAILED、CANCELLED | 无 | 重放只读取，不能复活。 |

未列转换拒绝并保持前态；同态幂等读与阶段推进分别处理。强保障结算使用冻结领域规则和 X1；终态提交无可持久半完成状态。接受序号作用域为世界/时间线/世代，不当作时间或水位。恢复按 PERSISTENCE 验证；完整恢复换世代、独立分支换时间线、局部恢复追加合法事件。对无法识别的版本拒绝切换，不静默清除承诺。
