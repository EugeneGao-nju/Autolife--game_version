# 地图命令与查询契约 v1.0.0

状态：2026-12-05 负责人批准的正式设计基线，工程验收仍待执行；见 [地图系统最终批准记录](MAP_SYSTEM.md#最终负责人批准2026-12-05)。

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
| create_scene | template_id/version, location_id, connections | P5 |

未实现动作返回 ACTION_NOT_SUPPORTED。建设权限不等于免费生成物件；资源、距离、所有权及可执行条件由行动系统定义，未定义时禁止对真实世界开放该动作。移除非空容器需明确内容转移规则，否则拒绝。任何操作不能破坏角色、出生点或 portal 的有效性。

## 2. 事务与并发

认证及格式检查 → 在写事务中检查当前 generation → 同事务查询幂等回执并比较规范化命令内容 → 对新命令检查 revision、权限、定义、边界、碰撞、占用、预留、资源、关联 → 计算变更 → 校验变更后状态 → 同一 SQLite 事务写完整状态、revision、追加历史、回执及待发布事件 → 提交后更新索引并通知客户端。失败不产生部分地图变更；若保存业务拒绝回执，查询与写入采用同一幂等键约束，保证并发重试只产生一个权威回执；拒绝不增加地图 revision。索引失效时重建或暂时拒绝请求，不使用旧索引放行。行动系统定义命令序列化、回执有效期及重试窗口；持久化系统定义具体保留、清理和恢复。重放回执前也要校验调用主体对结果的当前读取权限，禁止以旧回执泄露新近撤权的信息。

成功响应含 command_id、status=applied、world_generation、scene_revisions、change_id；失败含 status=rejected、error_code、可读原因及必要的最新版本。网络错误重试使用原 command_id；版本冲突后重新读取状态，新意图用新 ID。

错误码：INVALID_SCHEMA、UNAUTHORIZED、ACTION_NOT_SUPPORTED、GENERATION_CONFLICT、REVISION_CONFLICT、COMMAND_ID_REUSED、CELL_OUT_OF_BOUNDS、CELL_NOT_WALKABLE、EDGE_ALREADY_OCCUPIED、EDGE_BLOCKED、ENTITY_COLLISION、CELL_RESERVED、INVALID_ROTATION、INTERACTION_UNREACHABLE、REFERENCE_NOT_FOUND、PORTAL_INVALID、RESOURCE_INSUFFICIENT、CONTAINER_NOT_EMPTY、MIGRATION_FAILED。具体 HTTP 映射待接口 ADR。

追加式历史记录 change_id、command_id、actor_id、UTC 时间、scene_id、before_revision、after_revision、action、结构化变更摘要。历史用于审计而非唯一恢复来源。不得将密钥或私人认知内容写入历史。

## 3. 空间查询

get_location(actor)、observe_surroundings(actor)、find_entities(actor, filter)、get_interactions(actor, entity_id)、estimate_path(actor, target)、get_known_exits(actor)。结果含 scene_id、generation、revision、结构化位置或实体引用、可达性、路径长度（格数，非直线距离）及可用动作。距离与路径计算由程序完成；模型不得直接操作 DB。查询权限须按观察者裁剪，不能借寻路查询泄露未知或私有区域；观察范围、空间记忆及交互语义留待认知接口设计。玩家与 0 共用世界规则，但不必拥有相同感知权限。

地图命令通过统一行动协议和权限校验。后台管理、玩家、自动映射及 0 的受控建设均以可信调用身份进入权威引擎，不能借地图动作跳过世界法则；所有权、使用权、管理权、改造权分别校验。0 的行动协调从属于原认知主循环；空间缺失观察、内容来源及可见性由场景与感知接口提供。

## 4. R-M05 跨模块接口与验收门

以下是逻辑接口，传输字段与错误映射由相应子系统确定。地图只接受带可信调用上下文的写入；所有外部查询、拒绝及回执输出走授权视图。未知与未授权场景对调用者使用同级公共诊断；受限细节仅进后台审计。地图返回授权裁剪的结果与版本，拒绝不含隐藏场景 ID、障碍、路径长度或资源。后端不得信任调用方自报角色标签。

| 问题 | 责任方 | 地图当前接口 | 待定协议 | 完成阶段与可判定验收 | 未满足时不得进入 |
| --- | --- | --- | --- | --- | --- |
| M07 | ACTION_SYSTEM / TIME_SYSTEM | validate_space、reserve_step、commit_arrival、cancel_step、apply_change；在事务中校验 generation、静态/动态版本，返回裁剪后的冲突及权威结果 | 信封及规范化序列化、接受序号、超时/公平性、回执有效期、行动打断恢复 | P1 基础统一行动，单格碰撞和重复动作可复现；P2 在途和跨场景用例在取消、重启、安全重规划后保持占用一致 | P2 依赖基础行动门；P3 依赖在途恢复及跨场景门 |
| M08 | PERSISTENCE_SYSTEM | export_instance 返回完整逻辑状态、版本引用和一致性游标；prepare/validate 迁移副本；单库事务和 outbox 与状态同提交 | 联合检查点、跨库投递、人格文件校验、保留和恢复清单 | P2 基础恢复通过回滚；P4 联合快照核对世界与认知版本/游标；P6 完整、局部、分支恢复及失败回退 | P3 依赖基础恢复门；P5 依赖联合快照门；正式发布依赖 P6 恢复门 |
| M09 | SCENE_SYSTEM | 以稳定 ID 查询空间状态、边和入口，提供原子地图变更与历史引用；不复用 ID | 图注册表、归档/删除生命周期、可选快照、历史查找及缺失观察 | P2 往返、无效目标回滚及三级运行；P3 观察缺失保留记忆且无虚构经历；P5 删除/扩建覆盖外部引用、实体和迁移失败 | P3 依赖场景连接门；P4 依赖缺失观察门；发布扩建/删除前须满足 P5 门 |
| M10 | WORLD_RULES / PERCEPTION_SYSTEM | consume_trusted_context、query_authorized_space，执行前复核作用域与动作权限，输出过滤结果和原因 | 可信身份、四种权利、资源/能力、感知范围及认知映射授权 | P1 未认证写拒绝；P3 未知/私有场景查询与探路拒绝且不泄露；P5 自动映射、后台和建设入口共用授权与审计 | P2 依赖基本行动权限门；P4 依赖感知隔离门；未满足 P5 门禁止开放真实建设 |

子系统接口通过这些验收门后才可用于对应阶段；本契约不替代行动协调或认知主循环。
