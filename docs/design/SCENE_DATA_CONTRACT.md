# 场景数据契约 v1.0.0
状态：正式设计数据契约。数据库 DDL 由实施阶段定义。参见 SCENE_SYSTEM、SCENE_DECISIONS、MAP_DATA_CONTRACT 及 ../../contracts/scene.schema.json。
## 1 数据边界
Schema 定义权威场景注册表导出包（不是客户端授权视图、地图模板、完整世界存档或命令）。世界与时间线标识、generation、registry_revision、schema_version 分离。ID 不依赖名称，世界内稳定；历史按世界+时间线+ID 解释，分支继承历史，不跨分支自动合并。地图实例以稳定 map_instance_id 引用，模板版本及实际地图内容由地图契约管理，不复制地面数组。地图模板出生点和触发区为物理锚点，portal 模板实例化输入在注册时解析为场景权威边。地图运行导出保留既有 portal 形状的只读投影，注册表为恢复权威；导入及投影核对见补充规范。
## 2 记录及基数
|记录|关键字段|语义|
|---|---|---|
|Registry|world_id,timeline_id,world_generation,registry_revision,realm_root_region_id|每包单世界单时间线|
|Region|region_id,name,kind|world 下，normal/realm|
|Location|location_id,region_id,name,kind|恰一 Region|
|Scene|scene_id,location_id,map_instance_id,name,shape,tags,origin,existence,runtime,scene_revision,policy_ref,environment_ref|存在/废弃等已建实例；归档保留引用但非活动地图|
|SpatialGroup|group_id,name,location_ids,scene_ids|辅助分组非归属|
|Portal|portal_id,source_scene_id,source_anchor,target_scene_id,target_spawn_id,type,trigger,lifetime,status,transit_mode,hidden,paired_portal_id,edge_id,condition_ref,lifetime_rule_ref,quota_ref,traversal_duration,revision|有向边，门状态不复制|
|Tombstone|object_type,object_id,last_known_name,deleted_event_id,successors,archive_ref|当前删除索引；successors 为同类带类型身份引用列表，允许空|
|PendingEntry|pending_id,realm_id,entry_rule_ref,cause_event_id,revision|SCENE 管理的待生成入口，不能通行|
|Realm|realm_id,location_id,scene_ids,exit_policy_ref,generation_event_id|秘境关联，仍在归属树中|
规划/创建任务、改造操作状态独立于正式记录；在途、占用、实体、授权、知识和快照由相应系统管理，以引用关联。
## 3 语义验证
L1 JSON Schema Draft 2020-12；L2 记录内一致性（非空 ID、坐标 int32/z0、有限数值、标签、状态、触发与生命周期）；L3 全局引用和权限规则。L1 无法保证跨记录唯一、有效地图、出生点存在、图合法、真实权限；必须实现语义验证，不得仅凭 Schema 放行。Region/Location/Scene 唯一且父级存在；归档不得有可通行入边；当前删除身份仅 tombstone，恢复同身份时移出当前 tombstone 索引并保留不可变历史事件；存在与运行独立但归档必须 dormant；地图实例不得多场景权威共享。Portal 源锚点合法地面/触发区，目标 spawn 属于目标场景，配对引用互为反向并匹配端点语义，不要求两方向条件相同；触发格与自动到达出生点分离。物理门状态引用地图 edge；备用落点范围经地图验证。临时/周期/一次性规则引用有效世界时钟配置，退出路径需有向验证。历史引用可解析 tombstone，不可因清理日志失效。随机结果持久化、候选合法、重复请求不重新抽取。
## 4 其他逻辑数据（非本 Schema）
通行行动：action_id,actor_id,source_scene_id,source_anchor,target_scene_id,target_spawn_id,portal_id,accepted_sequence,phase,started_tick,due_tick,reservation_ref,recovery_policy_ref,generation；Confirmed/Transit/Frozen 互斥；Transit 持续保护源格，预留目标，匹配键包含世代/行动/角色/源目标。冻结身份无活动占用；详见补充规范。
Observation/Knowledge：observer_id,world_id,timeline_id,scene_id 或 clue_id,exploration_state,first_discovered_at,last_observed_at,observed_revision,evidence_refs,known_portals,source,certainty；未验证线索无真实隐藏 ID。访问历史与新鲜度分离。
Event：event_id,world_id,timeline_id,scene_id,actor_id,source,event_type,world_tick,recorded_at,revision_before/after,cause_event_id,change_ref,retention_class；跨场景事件可关联多个受影响 ID。表现不进入权威历史，审计受保护。
Snapshot：snapshot_id,world_id,timeline_id,scene_ids,scope,dependency_versions,event_cursor,hashes,created_at；记录地图与实体范围、关联权限、通道、环境、历史及冲突；联合存档按 W-038/042，不复制活跃 WAL。局部恢复不自动改变认知，复制采用新身份。字段最终由对应系统细化。
## 5 版本与迁移
schema_version 是结构格式；map template/definition version 不可变；scene_revision 和 portal revision 是权威变更计数；registry_revision 用于结构变化；world_generation 恢复时更新，时间线分支另 ID。不得用全局 tick 伪造局部修改。所有受影响版本事务内更新。未知字段核心结构拒绝；演进需版本化及联合备份副本验证，失败保留原状态。Schema v4 为场景系统 v1.0.0 正式设计格式，因 v3 曾接受 ordinary + teleport，本次收紧属于不兼容约束变更，需以结构版本辨识（v1–v3 均未正式发布），不宣称与地图 schema_version=2 是同一版本。当前未实现验证器或数据库。

## 6 注册表字段约束
管理根可空（尚未建根），非空须为唯一受保护 realm Region；realm Location 归属于它并与 realm 一一对应，成员恰为地点的场景。pending_entries 解析 realm、规则及因果事件，因果键及 pending_id 唯一，生成完成原子移除待生成记录并持久保存回执。Tombstone 统一类型身份键，当前索引与同身份当前存在记录互斥；恢复同一身份从当前删除索引移除，历史删除事件、快照及引用永久可追溯。successors 仅用于同类型继承，须存在且禁止自指/循环，不参与权限推导。

D14 要求 Portal 的 type=teleport 当且仅当 transit_mode=magic；door、stairway、passage 仅用 ordinary，保留开放时间、通行耗时和有效期。L1 双向校验，L2 重验，所有导入、注册、修改、恢复和迁移都须经过该约束。无显式配置时模板通道仍为 ordinary passage；只有显式授权配置可登记 magic teleport，禁止把非法旧值静默改成另一类型或自动赋予魔法能力。temporary/periodic 必须有有效世界时间规则，single_use 独立绑定 quota_ref，可附加时间规则；凡 expired 必须有规则证明已到期，行政停用改用 disabled。permanent 只能 enabled/disabled；额度耗尽与到期的持久顺序由 ACTION/TIME 裁定，共用额度耗尽时同事务标记尚未 expired 的关联边为 consumed，不覆盖已提交的 expired 状态。条件/强制要求条件引用。配额 reserved≤remaining，引用、互反及唯一和归档通行由 L2/L3 执行。

L1 所有核心结构拒绝附加字段；L2 拒绝重复逻辑键、无效状态及数值；L3 核对跨记录、地图、规则、授权、归档和保障。错误携带内部字段路径，外部只回授权诊断。整数0..9007199254740991用于版本、时间与时长，耗尽停止写入并批准迁移，坐标按冻结地图 int32。传输层按原始 UTF-8 字节解析、拒绝非法 Unicode 标量、重复键和非有限数值，在 binary64 之前比较精确十进制是否为整数及是否越界。接受数值等价的整数指数形式，拒绝被舍入成整数的分数。ID 以 UTF-8 字节精确比较，不裁剪或归一；至少有一个不属于 Unicode White_Space 固定表或 U+FEFF 的标量。Schema 使用显式码点集，跨 Python/ECMAScript 一致，禁止以运行时 `strip/\S` 代替。冻结模板 ID 仍按原格式读入，通过稳定映射进入注册表；不改变地图 Schema。

## 7 领域权威与写入接口

以下记录均包含 world_id、timeline_id 和具有权威写入含义时的 world_generation；旧世代写入拒绝。表中接口为逻辑边界。关联键与占用条件须在同一 SQLite 权威写事务检查，独立存储由持久 outbox 递交，不假设跨库事务。

| 权威记录 | 最小字段与唯一键 | 状态、写入与校验 |
| --- | --- | --- |
| SCENE + ACTION 退出义务 | guarantee_id、realm_id、actor_id、visit_id、landing_lease_id、service_id、capacity_plan_ref、policy_ref、legal_interval、queue_seq、status、revision；同一 actor/realm/visit 唯一 | join/realmify/rupture 校验全部义务后 admitted；request_exit 后 queued；同一行动 settle 后 redeemed。替换方案保留访问身份与排队顺序。持久容量计划含实际路径或受控返回能力、可再生容量/时隙、独占落点、排他消耗键及版本。角色无法以普通通道配额消费该义务。 |
| ACTION + MAP/ENTITY 行程及应急 | action_id、actor_id、mode、source_claim_id、target_lease_id、emergency_lease_id、quota_reservation_id、expiry_tick、arrival_tick、phase、accepted_sequence、revision；租约有 lease_id、purpose、scene_id、cell、holder、合法性依赖版本 | 接纳同时写目标和受控应急（magic 必须）；held→converted/released/atomically_replaced。全局场景格排他跨普通占用、退路、目标及应急。源物理占用独立于取消后是否有权成为确认位置。替换与场景变化同事务，重启验证未完成承诺后开放写入。 |
| SCENE + ENTITY 归档 | plan_id、source_scene_ids、dependency_versions、snapshot_hash、candidate_digest、assigned_cells (actor/scene/cell/tier/cost)、freeze_records、affected_events、status | 计划只读。确认对准确版本的计划重新做完整分配与写入验证，冻结、迁移、关边、事件和回执原子提交。冻结记录含稳定 actor/body、容器引用、可恢复余量、原归属与恢复事件引用。 |
| TIME + ACTION 定时及终结 | event_id、effective_tick、priority_class、accepted_sequence、action_id、clock_domain、phase、watermark；终结表含 outcome、chosen_position、candidate_digest、algorithm_version、random_evidence、change_id | 只按有效世界时间及已封口次序。按 X1 将位置、行动、占用/预留、配额、应急/退出保障、随机结果、版本、已结算/去重、水位、回执、历史事件及 Outbox 同事务提交。失败水位保持前态，后续不可跨越。正常确认、ruptured、cancelled 仅其一。 |
| SCENE/PERSISTENCE 历史和快照 | 事件带 object_type/object_id、event_kind、causal_id、before/after、effective_tick；快照含 snapshot_id、scope、timeline/source_generation、依赖域版本、稳定引用、内容哈希、游标、父快照 | 归档/删除/恢复为追加事件；当前索引是可重建视图。完整恢复同身份保留，更新世界世代，重新绑定活跃锁、队列和计划后才可写；分支另用 timeline_id。局部恢复保留现世代，按依赖选择写集，禁止克隆现有活体认知。 |
| COGNITION 消费 | `(world_id, timeline_id, event_id, recipient_id, consumer_kind, effect_domain)`；recipient_id 为实际稳定接收者、consumer_kind 为模块或类别、effect_domain 为副作用域 | 同键作用于注册、分发/转发、待投递、Inbox、副作用、ACK、重试及联合检查点，物理分区须等价。源事件可共享；收件义务分开持久化或由同事务证据无歧义重建。每位收件人单独核验授权和确认，Inbox 与效果原子提交，提交后 ACK；人格文件沿用可验证哈希与持久阶段。 |

联合检查点核对 registry、地图投影哈希/版本、全部 pending、在途/源/目标/应急及退出租约、已发/未发定时项与水位、排队序号、冻结及归档计划、身份事件、回执和未确认跨库投递。带版本清单和人格文件哈希在副本校验，缺引用或错世代不得切换。纯注册表导出可读取但不足以恢复这些其他领域状态。v1–v3 尚未正式发布。旧候选只能经显式迁移：先列出不兼容记录的 ID 与字段路径，由授权方确定修订项，在隔离副本转换并重新核验 v4、L2/L3 及在途保障一致性，通过后才可切换。禁止静默接收旧版本、自动添加魔法能力或从缺少保障的存档继续动作。地图 Schema 和模板结构不变。
