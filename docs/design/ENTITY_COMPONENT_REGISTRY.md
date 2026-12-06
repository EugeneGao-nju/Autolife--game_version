# 实体组件登记

状态 **Draft**。现有物件 Schema 顶层 `spatial`、`render`、`interaction_points` 及边状态继续使用冻结字段。下表大写名是逻辑组件名。现有顶层字段投影为相应逻辑组件，扩展字段只进 `components`，不得重复声明权威字段。注册集依据定义 schema 与注册版本解析；运行状态以该注册项的白名单和精确类型校验。任何可执行内容、未知字段、依赖环、冲突或悬空引用拒绝。候选字段均以能力开放门为前提。

| 逻辑组件 | 定义 / 运行状态 | 权威域 | 依赖及互斥 | 显式迁移责任 |
|---|---|---|---|---|
| Spatial | 既有 anchor、footprint、allowed_rotations / 已登记位置和旋转 | MAP 几何，ENTITY 位置 | 场景根才有活动位置；容器内无独立占用 | MAP/ENTITY 重验足迹与保障 |
| Physical | 既有 blocked_cells、edge_blocking / 物理变化按已注册规则 | MAP | Spatial；墙/门仅 MAP 边记录 | MAP 更新碰撞并重验空间 |
| Render | 既有 sprites 或 parts / 无权威状态 | 地图渲染资源 | 两种方案互斥，part 无实体 ID、碰撞、存档身份或交互 | 内容编译器检验资源、深度及引用 |
| Body | body_profile、可选完整性/能量能力 / 合法状态及数值 | ENTITY，WORLD_RULES 判定 | Spatial；当前非 Item、非可嵌套 | ENTITY/ACTION/RULES 校验绑定、行动及空间 |
| ActorBinding | 无定义内身份字段 / 引用当前绑定 | ENTITY | Body；双向唯一，禁直接表单赋值 | ENTITY/ACTION 更新版本并保存历史 |
| Item | capacity_cost，缺省 1 / 归属引用 | ENTITY | 可同 Container；无身体；不在容器内独立占地 | ENTITY 重算全祖先 |
| Container | capacity_units / 直接成员权威边 | ENTITY | 仅合法成员、无环；特殊空间关闭 | ENTITY/RULES 复核祖先与共享后代 |
| Inventory | 合法携持用途 / 指定随身容器引用 | ENTITY | Body；引用同域专用容器或显式分离子实体，唯一控制源 | ENTITY/ACTION 随身体闭包一致迁移 |
| Interactable | 既有 interaction_points + 受控动作引用 / 注册交互可用态 | MAP 几何，ACTION 能力 | 场内交互需 Spatial，携物交互需独立授权；禁自由代码 | MAP/ACTION 重验点与动作 |
| Readable | 阅读能力 / 可选公开书目状态 | ENTITY，PERCEPTION 投影 | ContentReference，交互入口需 Interactable；阅读不等于认知成功 | ENTITY/BRIDGE 核对授权与映射 |
| ContentReference | 允许的来源种类 / 稳定版本化引用、来源策略 | ENTITY 持引用，BRIDGE 持原内容 | 禁原文、凭据、任意 URL 执行；取回重验 | BRIDGE/ENTITY 显式重绑或保持受限历史 |
| RestFacility | 适用位置及能力引用 / 合法使用状态 | ENTITY，ACTION/TIME 协调 | Spatial、Interactable；不替代认知休息阶段 | ACTION/ENTITY 处理使用中设施 |
| LightSource | 环境配置引用 / 受控开关态 | ENTITY 状态，SCENE 环境，MAP 效果 | 影响场景时需 Spatial；渲染开关不改客观光照 | SCENE/MAP 复核观察 |
| Growth | 生长配置引用 / 已注册阶段、有效时间引用 | ENTITY，TIME/WORLD_RULES 判定 | 若影响几何须 Physical 且重验承诺；未批准校正关闭 | TIME/RULES/ENTITY 按有效序迁移 |

组合所有权按字段和域定义。独立子实体必须有独立稳定 ID、合法归属、生命周期和版本，明确计入迁移/权限闭包。渲染片段只据已登记角度和排序关系生成派生数据。允许 legacy 物件只具备原冻结字段；按原版本解释，增加逻辑能力必须显式迁移。L2 检查依赖、互斥、白名单和呈现约束，L3 检查权威引用与当前事务条件。
