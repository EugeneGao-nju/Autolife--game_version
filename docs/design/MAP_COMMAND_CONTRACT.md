# 地图命令与查询契约 v1.0.0-rc.2

## 1. 命令信封

```json
{"command_id":"cmd_000124","actor_id":"agent_0","world_generation":"g1","scene_id":"S001","expected_revision":108,"action":"move_entity","parameters":{"entity_id":"BC001","target_position":[5,4,0]}}
```

actor_id 必须由已认证调用身份验证，不信任模型或客户端自报身份。command_id 在世界 generation 与调用身份范围唯一；重复同内容返回原结果，重复 ID 不同内容拒绝。单场景可使用示例的 `scene_id` 和 `expected_revision`。跨场景命令的逻辑信封用 `expected_scene_revisions`（以场景 ID 为键的版本映射）覆盖所有会受影响的既有场景，包括起点；创建场景还须提供 `expected_registry_revision`，版本映射可为空，仅当没有既有场景受影响。两个场景版本表示法不得混用。服务端按动作和权威关联重新计算受影响集合，拒绝漏填或过期前置条件。字段是逻辑契约，具体传输协议服从 P0 接口 ADR。

| 动作 | 参数要点 | 目标阶段 |
|---|---|---|
| place_entity | definition_id/version, position, rotation | P2 |
| move_entity | entity_id, target_position | P2 |
| rotate_entity | entity_id, rotation | P2 |
| remove_entity | entity_id | P2 |
| set_edge_state | edge_id, target_state | P2 |
| set_ground | cell, tile_id | P5 |
| build_edge | endpoints, definition_id/version | P5 |
| remove_edge | edge_id | P5 |
| expand_scene | origin_cell, width, height, explicit_fill | P5 |
| create_scene | template_id/version, region_id, connections | P5 |

未实现动作返回 ACTION_NOT_SUPPORTED。建设权限不等于免费生成物件；资源、距离、所有权及可执行条件由行动系统定义，未定义时禁止对真实世界开放该动作。移除非空容器需明确内容转移规则，否则拒绝。任何操作不能破坏角色、出生点或 portal 的有效性。

## 2. 事务与并发

认证及格式检查 → 在写事务中检查当前 generation → 同事务查询幂等回执并比较规范化命令内容 → 对新命令检查 revision、权限、定义、边界、碰撞、占用、预留、资源、关联 → 计算变更 → 校验变更后状态 → 同一 SQLite 事务写完整状态、revision、追加历史、回执及待发布事件 → 提交后更新索引并通知客户端。失败不产生部分地图变更；若保存业务拒绝回执，查询与写入采用同一幂等键约束，保证并发重试只产生一个权威回执；拒绝不增加地图 revision。索引失效时重建或暂时拒绝请求，不使用旧索引放行。回执保留周期、清理与重试窗口由持久化 ADR 确定。

成功响应含 command_id、status=applied、world_generation、scene_revisions、change_id；失败含 status=rejected、error_code、可读原因及必要的最新版本。网络错误重试使用原 command_id；版本冲突后重新读取状态，新意图用新 ID。

错误码：INVALID_SCHEMA、UNAUTHORIZED、ACTION_NOT_SUPPORTED、GENERATION_CONFLICT、REVISION_CONFLICT、COMMAND_ID_REUSED、CELL_OUT_OF_BOUNDS、CELL_NOT_WALKABLE、EDGE_ALREADY_OCCUPIED、EDGE_BLOCKED、ENTITY_COLLISION、CELL_RESERVED、INVALID_ROTATION、INTERACTION_UNREACHABLE、REFERENCE_NOT_FOUND、PORTAL_INVALID、RESOURCE_INSUFFICIENT、CONTAINER_NOT_EMPTY、MIGRATION_FAILED。具体 HTTP 映射待接口 ADR。

追加式历史记录 change_id、command_id、actor_id、UTC 时间、scene_id、before_revision、after_revision、action、结构化变更摘要。历史用于审计而非唯一恢复来源。不得将密钥或私人认知内容写入历史。

## 3. 空间查询

get_location(actor)、observe_surroundings(actor)、find_entities(actor, filter)、get_interactions(actor, entity_id)、estimate_path(actor, target)、get_known_exits(actor)。结果含 scene_id、generation、revision、结构化位置或实体引用、可达性、路径长度（格数，非直线距离）及可用动作。距离与路径计算由程序完成；模型不得直接操作 DB。查询权限须按观察者裁剪，不能借寻路查询泄露未知或私有区域；观察范围、空间记忆及交互语义留待认知接口设计。玩家与 0 共用世界规则，但不必拥有相同感知权限。

地图命令通过统一行动协议和权限校验。后台管理、玩家、自动映射及 0 的受控建设均以可信调用身份进入权威引擎，不能借地图动作跳过世界法则；所有权、使用权、管理权、改造权分别校验。0 的行动协调从属于原认知主循环；空间缺失观察、内容来源及可见性由场景与感知接口提供。
