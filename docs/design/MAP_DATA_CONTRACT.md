# 地图数据契约 v1.0.0

状态：2026-12-05 负责人批准的正式设计基线，工程验收仍待执行；见 [地图系统最终批准记录](MAP_SYSTEM.md#最终负责人批准2026-12-05)。

## 1. 权威数据

资源库 → 物件定义 → 地图模板 → 完整运行实例 → 可重建索引。模板仅用于实例创建。SQLite 保存完整逻辑实例（允许规范化成多张表），不依赖相对模板差量恢复；不复制图片二进制。索引、渲染缓存不持久化为权威事实。

## 2. 模板协议

参见 [地图模板 Schema](../../contracts/map.schema.json)。模板包含 schema_version、template_id、template_version、metadata、grid、tile_dictionary、layers、edges、initial_entities、spawn_points、portals、trigger_regions、render_policy。初始原点固定为 (0,0)。ground.data 为 height 行、每行 width 个非负整数；0 表示无地面；非零编号映射到 tile_dictionary 的稳定资源及 walkable 属性。稀疏装饰记录 position、asset_id，不隐含碰撞。有效格需有地面；可站立格还须 walkable 且未被阻挡。地图形状可由无地面格裁切。

边结构引用固定版本定义，端点在 [0,width]×[0,height] 顶点范围内；至少一侧有有效地面。初始实体 ID 为模板局部 ID，实例化时映射到世界唯一实体 ID；引用也同步重写。portal 目标为世界场景 ID 与出生点 ID，由世界注册表解析，不是模板文件名。portal 激活方式首期为进入触发格；到达出生点不得立即反向触发（出生点与触发格分离）。可选 edge_id 指向同场景的门；通过门须满足状态规则。

## 3. 物件定义

参见 [物件定义 Schema](../../contracts/map_object.schema.json)。definition_id + definition_version 不可变；spatial.anchor 固定 [0,0]；footprint 和 blocked_cells 是相对偏移集合；allowed_rotations 为四方向子集。interaction_points 含唯一 id、offset、facing、actions。render.sprites 对每个允许角度引用资源 ID，depth_mode 与 occlusion_mode 只是视觉策略。render.sprites 适合单资源方案；render.parts 表示拆分方案，两者恰好选择一种。每个 part 含局部唯一 id 和 variants。variants 以角度字符串为键，每个启用角度至少有一个组件可用，允许部分组件只在特定方向出现。每个方向定义资源 asset_id、屏幕偏移 offset_px、实体锚点相对格排序点 sort_anchor、遮挡支持格 occlusion_cells，可选 after 指定同实体同角度的前置组件 ID。L2 检查资源存在、数值范围、局部 ID 唯一、角度覆盖及 after 无悬空/自指/环；同一方向的渲染片段不产生逻辑状态。原 sprites 方案仍逐角检查。components 为扩展容器；未注册的组件或状态类型须拒绝进入运行时。边缘结构 category=structure_edge，占地为空，由边定义与 edge_blocking 控制；其他类型占地非空且含锚点。门状态 open/closed/locked，锁定门不可直接打开；普通墙结构 intact，拆除删除边记录。具体组件规则由实体和行动系统补充。

## 4. 实例与存档

场景记录包含 scene_id、location_id（父地点）、template_id/version（来源）、schema_version、revision、origin_cell、width/height、完整地面字典与数组、装饰、边、出生点、portal、trigger、render_policy。实体记录包含世界唯一 entity_id、definition_id/version、scene_id、position、rotation、state、revision。地点归属区域；若缓存 region_id，必须与归属树一致。实体及容器归属由统一实体服务维护；容器内书籍不拥有独立地面占用。角色及其他动态实体也纳入恢复。保存引用的定义及资源版本清单，旧定义不得在仍被实例引用时删除。认知记录通过授权的稳定引用关联，不把原始网页、私人对话或人格全文直接复制进公共地图。

## 5. 版本与扩建

schema_version 表示格式；template_version 与 definition_version 表示不可变发布版本；revision 表示实例状态变化。另需世界 generation（恢复或替换存档时更新）防止旧客户端写入。地图实例 revision 对成功修改单调递增；普通世界 tick 不无条件增加地图 revision，角色占用冲突在事务内实时检查。修改影响多个场景时分别更新其 revision，保持事务原子性。

扩建以新 origin 与尺寸表示，保留旧逻辑坐标、边、实体 ID 与交互引用。新增格初始无地面，填充必须显式指定；不能自动改变门或外墙。缩小、重编号不在首期支持范围。升级时按 W-038/W-042 先做经验证的一致性联合备份，在副本显式迁移并校验后切换；失败保留原状态。地图事务本身不保证认知数据库和人格文件的一致性；按上位规范协调写入边界、持久跨库投递和去重，快照清单绑定时间线、依赖版本、事件游标及哈希。局部恢复作为当前时间线新事件；完整恢复包含 0 的认知状态，独立时间线不自动合并。旧模板不自动覆盖实例。纯美术更新若改变锚点或遮挡行为也须回归验证。

## 6. 校验层级

L1 JSON Schema Draft 2020-12；L2 语义（尺寸、字典、坐标、边规范化、旋转、占地、通行、状态、资源）；L3 世界关联（场景、出生点、portal、跨场景引用、定义版本）。Schema 无法独立表达动态尺寸关系和跨记录约束，必须另写 Python 校验器。未知字段在核心结构拒绝，扩展容器由注册表校验。

## 7. 时间、运行与删除边界

场景归属、通行图和存在状态由场景服务管理；活跃、后台、休眠与存在状态正交。移动段时间采用权限主体的权威模拟时间语义，客户端插值不推进世界时间。宿主停机冻结世界、认知与生活活动；有限自然环境校正由时间系统白名单管理，不补发移动、探索、建设或认知事件。场景删除按 W-004 清理连接并处理实体，允许删除前快照，场景 ID 不复用，保留历史引用和既有记忆。感知服务在 0 实际发现缺失时才生成缺失观察。删除策略和历史查询接口由场景系统定义。

## 8. rc.3 格式版本与模块提供面

模板与物件定义 Schema 版本升为 2。坐标范围从无上界收紧为有符号 32 位，且 v1 校验器不认识 parts，属于双向契约变化。发布版本和 schema_version 分离；既有 v1 定义按原版本加载，显式迁移时先在联合备份副本验证约束并重建派生索引，超界或缺资源时保留旧版与原实例。不可变的原定义版本继续可追溯，任何迁移不静默覆盖存档。L2 要求浮点视觉偏移有限，权威整数另按 [MAP_SYSTEM §2.1](MAP_SYSTEM.md#21-r-m04-数值契约) 验证。

地图对外提供完整实例快照、immutable 模板及定义资源版本清单、事件游标、版本检查和事务执行。持久化系统协调世界与认知检查点并决定完整/局部/分支恢复；地图模块只能应用由该系统验证和授权的切换，不能自行恢复整个世界。场景系统管理归属及图，地图提供稳定 ID、边与完整空间状态。动作及权限接口和验收依赖见 [MAP_COMMAND_CONTRACT.md](MAP_COMMAND_CONTRACT.md)。
