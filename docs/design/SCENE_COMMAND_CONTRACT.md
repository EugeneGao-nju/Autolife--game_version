# 场景命令与查询契约 v1.0.0-rc.2
状态：候选逻辑接口，HTTP/鉴权/序列化由 ADR-006 细化。继承 MAP_COMMAND_CONTRACT，不替代它。
## 1 信封与处理
command_id, actor_id（可信认证上下文核验）, world_generation, action, parameters；单场景 scene_id+expected_revision 或跨场景 expected_scene_revisions（不可混用）。创建提供 expected_registry_revision；所有注册表结构变更必须检查该版本。服务端重算所有受影响既有场景集合，拒绝漏填或过期。地图 expected_revision 原义保持；场景/地图/实体/policy 的额外依赖采用明确分域前置条件，具体编码待统一行动协议；未解决前不得开放相关跨域写入。幂等键为世代+调用身份+command_id，同内容回原结果（复核当前读权限），异内容拒绝；先验世代再查回执，新意图新 ID。命令接受与最终完成为不同状态，不得把 accepted 当 applied。超时、取消、重启、回执保留及规范化序列化由 ACTION/TIME/PERSISTENCE 确定。
认证格式→写事务内世代/回执→新命令版本、权限、资源、依赖、碰撞与预留校验→构造并验证后状态→同事务写状态版本历史回执outbox→提交后索引/通知。索引失效重建或拒绝，不能用旧索引放行。跨库投递以世界、时间线、事件、消费角色与副作用域复合键去重并按当前授权裁剪，真实事件可重试，禁止补造停机经历。拒绝不产生部分状态或成功事件。
## 2 命令与前置条件
|命令|主要参数与校验|阶段|
|---|---|---|
|register_scene|location_id,template/version,map instance,合法出生点和连接；可信初始化或导入|P2|
|traverse_portal|portal_id,actor当前位置,目标spawn,行动预留；再次验证源目标及法则|P2|
|create_portal/update_portal/remove_portal|源锚点、目标spawn、类型、条件、配对、在途影响|P2配置/P5动态|
|create_scene|模板/蓝图、地点、连接，统一地图应用入口|P5|
|modify_scene/expand_scene|目标场景、明确修改、地图扩建参数；保留坐标与实体|P5|
|reparent_scene|目标合法地点、权利继承冲突、旧归属历史|P5|
|split_scene/merge_scenes|明确继承 ID、坐标映射、实体/通道/事件迁移|P5|
|detach_to_realm|上级删除范围、存续场景分组、候选入口、出口规则、在途处置|P5|
|abandon_scene/reactivate_scene|存在状态及规则验证|P5|
|archive_scene/delete_scene|依赖处置方案、可选快照、历史标识|P5|
|restore_scene|snapshot_id,scope,冲突处置、确认版本|P6|
|clone_scene_snapshot|snapshot_id,新身份分配、权限与引用重写|P6|
基础生命周期注册、验证及恢复门在 P2，真实动态破坏性操作 P5；P6 高级局部恢复。未实现/未定义法则/未过门均拒绝。命令目录非已开放 API。上级空间删除必须走秘境化协调流程，不提供无检查级联删除。查询与预览不写实体位置。通行耗时执行阶段持久化，不跨旅行持有数据库事务。并发按接受序号及稳定 ID 次键，确认/取消只释放匹配预留；一次性边并发仅一个合法成功。
## 3 查询
角色：get_current_scene,get_known_scenes,get_known_exits,observe_scene,estimate_scene_route,get_known_scene_history,get_scene_interactions,get_environment；与地图 get_location/observe_surroundings/find_entities/get_interactions/estimate_path 共用授权过滤。后台：inspect_world_registry,inspect_portal_graph,inspect_scene_state,inspect_scene_history,inspect_scene_runtime,inspect_reference_integrity,preview_scene_snapshot。可信调用上下文不接受模型自报角色；未知/未授权使用同级公共诊断，禁止泄露隐藏 ID、数量、路径代价、障碍或私有内容；授权变化后重新过滤旧回执及缓存。后台操作不变更玩家知识。角色响应仅含授权视图及不因隐藏变更改变的版本/游标；禁止公开全局版本。G-S04A 未过不开放真实查询、预取或相关回执。
## 4 错误及结果
继承地图 INVALID_SCHEMA,UNAUTHORIZED,ACTION_NOT_SUPPORTED,GENERATION_CONFLICT,REVISION_CONFLICT,COMMAND_ID_REUSED,CELL_OUT_OF_BOUNDS,CELL_NOT_WALKABLE,EDGE_ALREADY_OCCUPIED,EDGE_BLOCKED,ENTITY_COLLISION,CELL_RESERVED,INVALID_ROTATION,INTERACTION_UNREACHABLE,REFERENCE_NOT_FOUND,PORTAL_INVALID,RESOURCE_INSUFFICIENT,CONTAINER_NOT_EMPTY,MIGRATION_FAILED；新增 SCENE_STATE_CONFLICT,SCENE_HAS_DEPENDENCIES,TRANSIT_CONFLICT,REALM_EXIT_UNAVAILABLE,RESTORE_CONFLICT。授权裁剪后的公共诊断可能统一映射，后台记录真实内部原因。成功 applied 返回 command_id,world_generation,scene_revisions,change_id；拒绝 rejected 返回 error_code、可公开原因及必要版本；异步接受返回 action_id 与状态查询引用（具体字段待行动 ADR）。网络重试原 ID，冲突重新读取并生成新意图。
## 5 跨模块接口
MAP: validate_space/reserve_step/commit_arrival/cancel_step/apply_change/export_instance；SCENE: registry/graph/query/validate_transition/prepare_lifecycle；ENTITY: resolve_identity/position/occupancy（名称候选）；ACTION/TIME: 接受顺序、在途、调度、暂停、恢复；RULES: consume_trusted_context/权限与能力判断；PERCEPTION: query_authorized_space/缺失观察；PERSISTENCE: 事务、export/prepare/validate、联合检查点；COGNITION: 授权事件消费；CONSTRUCTION/SOCIETY: 蓝图、资源及社会权利。M07–M10 原门不降级，具体参见 SCENE_ACCEPTANCE。所有名称为逻辑接口，不承诺 Python 签名或 HTTP URL。

## 6 rc.2 逻辑互通及安全约束
单场景 expected_revision 与跨场景 expected_scene_revisions 均保留地图版本语义；额外 expected_dependencies 以 domain/id/revision 条目明确 scene/entity/policy/portal 等必要读写依赖；权威调用要求精确集合，角色调用以不透明 view_token 绑定 principal、权限及公开依赖，服务器重新计算隐藏依赖并在事务内验证，不要求角色枚举隐藏 ID。结构写入 expected_registry_revision 由可信内部协调器补足；不向角色泄露。普通查询版本使用授权投影规范化摘要或稳定视图计数，禁止全局游标/ETag；拒绝和回执也按授权视图重构。逻辑成功/拒绝/接受示例与状态机见补充规范；实际 HTTP 映射仍待 ADR-006。角色不能通过公开命令直接构造管理写入。D04/D06 属受控世界事件，不是玩家任意传送命令。
