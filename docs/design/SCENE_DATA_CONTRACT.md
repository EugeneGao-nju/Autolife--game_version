# 场景数据契约 v1.0.0-rc.2
状态：候选，非数据库 DDL。参见 SCENE_SYSTEM、SCENE_DECISIONS、MAP_DATA_CONTRACT 及 ../../contracts/scene.schema.json。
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
|Portal|portal_id,source_scene_id,source_anchor,target_scene_id,target_spawn_id,type,trigger,lifetime,status,hidden,paired_portal_id,edge_id,condition_ref,lifetime_rule_ref,quota_ref,traversal_duration,revision|有向边，门状态不复制|
|Tombstone|scene_id,last_known_name,deleted_event_id,successor_scene_ids,archive_ref|删除身份及历史|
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
schema_version 是结构格式；map template/definition version 不可变；scene_revision 和 portal revision 是权威变更计数；registry_revision 用于结构变化；world_generation 恢复时更新，时间线分支另 ID。不得用全局 tick 伪造局部修改。所有受影响版本事务内更新。未知字段核心结构拒绝；演进需版本化及联合备份副本验证，失败保留原状态。Schema v2 为 rc.2 候选新格式（rc.1 尚未发布），不宣称与地图 schema_version=2 是同一版本。当前未实现验证器或数据库。

## 6 rc.2 附加结构与不变量
realm_root_region_id 可空（尚无秘境），非空指向唯一受保护 realm Region；realm Location 全部归属于它，每个秘境与一个地点一一对应，成员恰为该地点所有场景。Tombstone 增加 object_type=region/location/scene（保留原 scene_id 字段改名 object_id），当前活体索引不与同类型当前 tombstone 共存，历史永久保留删除/恢复事件。Portal quota_ref 仅 single_use 必填，独立边默认不同配额引用，共享需显式同一引用；配额记录由场景系统权威管理，注册表导出 quotas（quota_id,remaining,reserved,revision），reserved<=remaining 由 L2/L3 检查。conditional/forced 必须有 condition_ref，永久边不可 expired/consumed，非 single_use 不可 consumed。所有版本与时长整数不超过 JS MAX_SAFE_INTEGER，耗尽前停止写入并通过获批迁移升级格式，不回绕。ID 非纯空白。冻结居民、随机结果、历史、出口承诺与视图数据属于各权威系统的逻辑记录，不是 registry Schema 的所有内容。字段及语义见 [补充规范](SCENE_REVIEW_RESOLUTION.md)。
