# 实体命令与事件契约

状态 **Draft**。能力名为逻辑登记；传输、最终动作名与序列化留 ADR-006 与 ACTION。继承 [地图信封](MAP_COMMAND_CONTRACT.md) 和 [场景信封](SCENE_COMMAND_CONTRACT.md)，等效入口规范化为同一操作。既有地图动作继续走同一协调器。

## 信封、条件与提交

认证取得可信 principal、actor、world/timeline scope、权限及控制上下文。请求包含 command_id、actor_id、world_generation、action、parameters；单地图用 scene_id + expected_revision，多地图用 expected_scene_revisions，两者互斥。按冻结规则没有既有场景受影响时可用空映射。分域 expected_dependencies 列出相关 entity、identity、binding、definition 及其他权威域的 id/revision，场景注册表写入带 expected_registry_revision。角色写入用 view_token 绑定世代、作用域及授权版本；服务器填充隐藏依赖，事务复查且仅返回授权结果。Map expected_revision 仍指地图版本。只读取相关版本，隐藏的无关写不能造成公开差异。

执行顺序为认证与输入规范化、进入权威事务并验当前世代、查 scoped 幂等回执、复算受影响闭包及读写集、验可信控制和权限、依赖版本、空间、循环、祖先容量、行动、有效序及保障、验证后态、原子提交。权威事务写状态、版本、历史、回执和 Outbox。准入或接受仅是 accepted；终态提交后才报 applied。复算须覆盖旧新父链、每个后代、空间和可兑现承诺。认知桥跨库消费不加入世界事务；同库必须遵守 X1，禁止提交后补写权威数据。锁内重新验证版本；重启由持久状态重建索引。故障回滚，无部分写。命令键沿用认证调用身份及世界世代范围，按世界/时间线隔离；重复同内容在当前授权投影下返回原回执，同键异内容拒绝。网络失败用原 ID 重试，意图改变/冲突后重读获新 ID。

| 能力组 | 最小参数与专属前提 | 成功及关闭门 |
|---|---|---|
| register_identity / create_entity | 类型、定义版本、授权身份、创建来源或稳定模板映射 | 独立版本及历史；A3 另需授权 |
| query_entity / query_history | 稳定引用、投影作用域与授权游标 | 无副作用；真实开放前 G-S04A，观察 G-S04B |
| place_entity / move_entity / rotate_entity | 定义或实体引用、冻结地图坐标与旋转 | MAP 合法，单域版本按原义；跨场景仅 X1 |
| transfer_item | 物件、预期父或地面、目标，以及闭包与权利上下文 | 归属、状态、历史及回执原子；共享处置或特殊空间未定义时关闭 |
| bind_body / unbind_body | 身份、身体、当前绑定条件、可信协调许可 | 双向唯一；在途或重获规则缺失时关闭 |
| freeze_entity / restore_entity | 目标、合法原因、恢复政策、闭包；归档由 SCENE | 保存余量；恢复原 ID 前验证身份、版本、位置；局部恢复交 PERSISTENCE |
| delete_entity / remove_entity | 目标、处置权、非空原子疏散计划及引用处理 | 类型化历史；无合法计划则拒绝；身体删除须生命周期计划 |
| migrate_definition | 原目标版本、显式状态变换计划及备份证据 | 验组件、权限、地图、容器和历史；正式迁移须过 P6 |
| map_content / copy_entity | 固定来源、用途及许可、六维投递键或独立复制因果 | 原子登记映射效果；合法复制新 ID；真实认知须过 P3 |
| update_component | 注册的类型化操作及该组件许可的参数 | 仅登记动作可写对应字段，拒绝任意字段 PATCH |

拒绝沿用地图/场景错误语义，例如 GENERATION_CONFLICT、REVISION_CONFLICT、COMMAND_ID_REUSED、CONTAINER_NOT_EMPTY、CELL_RESERVED 和 ACTION_NOT_SUPPORTED。公开错误经 G-S04A/B 过滤，未知及不可见同级；不得暴露隐藏实体、依赖数量、版本、路径、历史或私人来源。可见 ETag、游标仅绑定可见投影；按主体和权限分区缓存。旧回执、资源清单、URL、重定向及缓存命中重新鉴权；撤权使旧结果失效，后台审计不生成玩家观察。隐藏等价需比较状态码、内容、元数据、响应与预载行为，计时另测。

## 空间参与与事件

普通在途源格持续排他、目标预留和反向边冲突遵守 MAP。D09 的全部退出保障与 D10 独立应急租约均须受实体及权限变更保护；无法维持时同事务替换全受影响保障，或否决。D12 按锁内合法集合使用场景随机机制，空候选用独立应急格；配额成功消费，取消/破裂释放未消费项。D13 使用有效时间，同刻到期/硬边界在通行终结前，随后普通写入。X1 原子提交实体位置、行动终态、占用/租约、配额及保障、随机结果、版本、去重和水位、回执、历史及 Outbox。失败无水位推进。提交后只投递、失效缓存、重建索引和显示。

实体事件候选包括登记/创建（实际新增）、绑定变更（历史区间变动）、归属变更（地面或父改变）、冻融（运行状态实际改变）、删除（墓碑提交）、定义迁移（实例切换）、映射（新效果提交）。使用 change_id 与行动或场景事实的因果引用，同一移动/通行采用既有行动或场景事实，实体资料作为关联摘要，不再发布独立经历。缺失观察由 PERCEPTION 实际发现，非删除事件自动派生。事件命名、序列化、保留及公共错误映射留 ACTION/PERSISTENCE 联审。认知投递保持冻结六维键，ACK 只确认可持久查证的效果。
