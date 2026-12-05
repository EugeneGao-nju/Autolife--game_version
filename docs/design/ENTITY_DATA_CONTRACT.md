# 实体数据契约

状态 **Draft**。本章字段为逻辑记录；现有地图、场景 Schema 与内部引用仍以其冻结契约为准。组件见 [登记](ENTITY_COMPONENT_REGISTRY.md)。

## 主键与版本

| 记录 | 最小逻辑内容与约束 |
|---|---|
| WorldScope | world_id 是世界，timeline_id 是独立因果线，world_generation 是当前写入栅栏。分支另建时间线；恢复/替换更新世代。引用与索引必须验证作用域，即使 ID 文本相同。 |
| PrincipalContext | principal_id 是认证主体；有效可信控制上下文绑定 actor_id、控制来源、授权范围和版本、期满与世代。会话变更不重建游戏身份。 |
| Identity | identity_id 是稳定游戏参与者，kind、cognition_ref（可空）、状态、identity_revision。后台、0、探索者及居民分别登记；无人形后台可无 actor 或身体，仍须走可信命令入口约束。 |
| Actor | actor_id 是统一行动引用，关联唯一 identity_id 及可信控制来源；首期候选跨身体稳定。无身体时仅允许规则已定义的无身体操作。 |
| BodyBinding | identity_id、actor_id、body_entity_id、binding_revision、起止变更引用及原因。有效绑定映射双向唯一；审计历史追加。冻结绑定保留唯一性且停止活动。 |
| EntityInstance | entity_id 世界唯一；不可变 definition_id/definition_version；地图放置使用 scene_id、position、rotation；state 为注册运行状态；revision 为独立实体实例版本。带 creation_origin、存在/冻结状态、归属类型、作用域与必要权利及历史引用。 |
| Definition | 引用既有 `map_object.schema.json`；同版本内容固定，发布新版本以显式迁移应用。 |
| ContentRef | source_namespace、source_kind、稳定 source_id、固定来源版本或不可变版本定位、provenance、用途与可见性策略引用。有源版本变化时通过显式映射变更更新；run_id 只关联审计。 |
| EntityHistory | change_id、可信主体、命令及因果引用、UTC 审计时间、适用有效序位、对象类型、前后版本及最小结构化摘要；tombstone 记录稳定 ID、最后类型和终止事件，禁止复用。 |

schema_version 标识结构；definition_version 标识发布内容；scene revision 仍按地图原义；registry_revision 只按场景注册表规则；实体、绑定及授权版本分域。版本整数继承 SCENE 安全上界，溢出拒绝并显式迁移。普通时间 tick、显示变化和授权视图读不推进实体版本。一次变更对实质修改记录递增一次，祖先若权威记录未变仍须加入依赖核对，否决时完整保持前态。

## 位置与携物

归属为标记联合：地面 MapPlaced、直属 ContainerOwned、冻结档案或经规则确认的无活动位置（如尚未具现的内部草案）。地面记录沿用地图位置和旋转；容器内无独立 scene_id/position 或地面占用，授权显示位置可沿祖先解析。地图导出仍采用冻结字段形状，只有适用地面记录进入其空间投影；容器与冻结全量通过领域导出恢复。身体位置继承 Confirmed / Transit / Frozen。Transit 保存源格排他责任与相关 ACTION 引用，目的格未确认；冻结只保存历史锚点和合法恢复条件，不提供活动占用。跨场景更新只参与 SCENE X1。无 Scene 格不得把 Location/Region 当坐标。MAP 数值、旋转、边、占地、通行与冻结 Tiled F24–26 完整保留，不从显示推导物理或权利。

一个物品一个直属父容器或地图根。父容器必须存在、可容纳、同世界同线；拒绝自连、环、双父和跨域直接转移。containment 是结构归属，possession 是当前持有/控制事实，ownership 是权利记录。所有、访问、使用、管理、改造、处置分别验证，不随放入转移。容器转移检查根及其全部后代、共享权和源目标祖先；可行时类型化同一事务迁移，否则拒绝。空容器删除合法前提兼有处置权、无承诺及引用妥善终结；非空必须附授权的原子疏散计划。普通物品默认成本 1，容器总成本为自身成本和后代成本；容量比较的是直属孩子总成本之和，祖先全部重算，使用精确非负安全整数，超预算拒绝，迁移容量配置时显式复核全闭包。首期保留每件独立 ID，仅视觉聚合。

## 导出、视图及迁移

内部逻辑导出覆盖实体、已引用不可变定义和资源清单、身份和绑定历史、归属、冻结余量、墓碑、版本、事件游标与未确认义务引用。场景和地图的运行投影与其权威恢复清单共同验证。授权视图按 G-S04A/B 裁剪字段、关系、错误和资源；公开视图版本仅绑定可见投影。DB 表、外键、索引、存储名称、传输和保留期限留相关 ADR/持久化评审。逻辑约束须能在单权威事务并发执行，派生索引可重建。

冻结的旧定义按原 schema 加载；仅在 L1 结构、L2 组件/数值、L3 权威关联及空间验证均通过后发布新版本。迁移在已验证联合备份副本显式重写引用及必要状态，先核对占用、租约、权利、历史和资源；成功后切换，失败保留旧版及权威状态。未识别组件/状态拒绝进入运行，历史保留不授权重新运行旧动态代码。
