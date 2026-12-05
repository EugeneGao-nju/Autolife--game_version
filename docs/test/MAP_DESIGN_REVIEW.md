# DESIGN-REVIEW-MAP-001 地图系统独立审查

日期：2026-12-05。结论：**CONDITIONAL PASS**。v1.0.0-rc.2 可提交负责人复核与归档。开放的渲染、并发、导入、协议和存档事项仍须在相应实现前处理。实验使用独立参考算法与合成数据。

## 1. 基准与来源

- 分支 docs/map-system-v1。上传提交 b0b4acc492102b99c6e05f61f49ad8ac82fb7cc4。上位[世界总体架构 v1.0](../design/WORLD_ARCHITECTURE.md) 来自 10a7300。审查依据为 AGENTS、TDD、目录规范、上位架构、ADR-002、P0-02 技术与工程审查报告，以及原型前后端与测试。
- 原 ZIP 为 docs/design/Autolife-map-spec-v1.0.0-rc.1.zip，SHA-256 为 44747ac42b269aa75f9278d694f6fbafaca55b33a9cd2ebf20e7a035c1d07ceb。上传 Git blob 和本地文件均吻合。原包可经 `git show b0b4acc:docs/design/Autolife-map-spec-v1.0.0-rc.1.zip` 从历史恢复。以下是归档路径及 ZIP 内原件哈希。两份 Schema 的数据格式版本仍为整数 1。

| 路径 | 原件 SHA-256 |
| --- | --- |
| [MAP_SYSTEM.md](../design/MAP_SYSTEM.md) | 0b20bfdd06728d1b9c70229eefef2d5124a6ad069164d7abfa4aca32a0878a26 |
| [MAP_DATA_CONTRACT.md](../design/MAP_DATA_CONTRACT.md) | 892f2d532c7cf421fd667ecce2c1ce9300b095cbf5e8f79600650742be6c4d03 |
| [MAP_COMMAND_CONTRACT.md](../design/MAP_COMMAND_CONTRACT.md) | 7358c1fef2bc0405617ded878aee27e1dc3c50108e9a7d7f924b40531a4b2221 |
| [map.schema.json](../../contracts/map.schema.json) | 5f41997bcad5253d0fa735b0082e727cd9bc006c7a123b49ad003c852b68a9df |
| [map_object.schema.json](../../contracts/map_object.schema.json) | 712e4a2cf5c4874420ae607ab0df793ad2d5e9a37826c07e2b1f587566d1b260 |
| [MAP_ACCEPTANCE.md](MAP_ACCEPTANCE.md) | 5026825aec86ac9b67698e69531bcc592de1184b37974524e0eef65c04db8d36 |

## 2. 问题、修订与验证

共 13 项。P0 0、P1 6、P2 6、P3 1。P0 指不可接受的发布或数据风险，P1 指冻结或对应工程实现前的高优先级事项，P2 指子系统技术及验收细节，P3 指追踪性。统计包含已修项。

| 编号 | 级别与状态 | 修改前、修改后、原因与验证 |
| --- | --- | --- |
| M01 | P1 已修 | MAP_SYSTEM §2 把位置列为第四归属层，DATA §4 只含 region_id。现按 W-001 补地点并以 location_id 表示父级；位置留在场景内部。静态对照通过，上位基线未改。 |
| M02 | P2 已修 | MAP_SYSTEM §2/§4 未给出镜头反算、按移动对查询共有边的公式及面向旋转映射。补 CSS/视口/镜头变换、无方向边键和面向向量。精确分数、负边及四次旋转探针通过。 |
| M03 | P1 部分修订 | MAP_SYSTEM §5 原仅要求不要直接使用像素。补有限等距点标记的 tileheight、中心/顶点、GID 掩码和 firstgid 规则。参考上游代码，点坐标、无效 GID、确定性探针通过。tile object、图层及 tileset 偏移和完整源包子集待确认。 |
| M04 | P1 待决策 | MAP_SYSTEM §3 缺多格遮挡依赖构边规则、透明/裁切顺序和循环诊断。U 形家具反例需要分别在角色前后绘制同一家具的不同部分。建议确认支持形状、切片锚点、局部依赖及循环处置。 |
| M05 | P1 待决策 | MAP_SYSTEM §4 缺稳定调度顺序、预留释放与重启策略、动态导航失效规则。参考事务验证同格唯一胜者、交换拒绝和回滚。公平性、过期及跨场景并发仍需正式协议与测试。 |
| M06 | P2 已修 | 原 map.schema 末尾美元符在 Python 接受带换行的数字键，且允许负模板位置；物件 Schema 允许旋转 90° 却无对应 sprite。收紧字典键结尾及模板非负坐标，对允许角增加 sprite 必填。rc.1 接受三个反例，rc.2 均拒绝，合法样例通过；运行实例与相对偏移仍支持负值。动态尺寸、跨记录引用、碰撞格子集仍归 L2/L3。 |
| M07 | P1 部分修订 | COMMAND §1/§2 只示例一个 revision，跨场景无字段载体；查回执早于 generation 检验。补按场景版本映射和注册表版本，在同一写事务先验 generation、再查回执比较载荷。原型同类测试通过。正式命令 Schema、规范化序列化、回执窗口和跨场景联调仍待接口 ADR。 |
| M08 | P1 部分修订 | DATA §5 原仅说备份和失败回滚。补 W-038/W-042 的联合备份边界、副本验证切换、事件游标和哈希、完整/局部/分支恢复区分。单库合成故障验证过；联合跨库和人格文件一致性未执行。 |
| M09 | P2 部分修订 | DATA 原未说明场景删除的历史和感知语义。补清理连接、实体处置、可选快照、ID 不复用和实际发现缺失才生成观察。按 W-004 静态复核；删除事务和历史查询契约留给场景系统。 |
| M10 | P2 部分修订 | DATA/COMMAND 原未明确自动映射和后台权限、时间及场景运行边界。补分权、统一引擎入口、认知主循环优先、运行/存在正交及停机冻结。核对 W-006–W-010、W-017–W-029、W-034；权矩阵和未知空间探测防泄露未验。 |
| M11 | P2 已修 | ACCEPTANCE T01–T28 缺显式分层负例、旧 generation 回执、多场景版本、联合存档、Tiled 边界及缩放向量。增加 T29–T34，保留原阶段和测试；正式套件待实现。 |
| M12 | P2 待决策 | 半开边界公式在实数上正确，浮点边界未定：Python 的 nextafter(0.5,-inf)+0.5 舍入成 1。保留数学规则，后续确定 TS/Python 精度、范围、容差与跨语言夹具。 |
| M13 | P3 已修 | 四份 Markdown 从 rc.1 调整为待复核 rc.2，补正确契约链接及上位阶段来源。六件全部归档，D01–D20 逐条不变。 |

## 3. 上位 44 项决策和原型兼容性

| 决策 | 边界与核对结果 |
| --- | --- |
| W-001–002 | 四级空间树和通行图分离。场景模板与实例分离，客观布局可接受受控认知映射。 |
| W-003–006 | 自动映射和主动改造同经引擎；删除保留历史及可选快照；模板和组合均预留；运行/存在正交。 |
| W-007–010 | 倍率、昼夜归时间系统；停机冻结，有限环境校正不生成地图动作；生活协调从属于认知主循环。 |
| W-011–016 | 分层法则和特殊能力权限由规则系统决议；地图负责占用、通行及连接，资源、身体和代价仍由相应系统管理。 |
| W-017–023 | 身份/认知/身体分离；所有角色走可信行动入口。后台创造者、0 的自主性、居民权限、免费 API 和制度另归责任模块。 |
| W-024–029 | 感知依观察者授权，认知内容保留来源；地图不写人格，重大事件由上位认知完整性检查决定结果。 |
| W-030–036 | 允许带负坐标扩建，保留坐标和 ID；未知已存在与未创造区分；蓝图和组件通过受控命令执行，区分各类权利与可配置容量。 |
| W-037–044 | 私有联合快照、保留与恢复归持久化；地图提供版本/游标/引用，局部恢复追加事件，独立分支不自动合并，单时间线单权威实例。 |

也核对 R-001 至 R-010 的最终修订，包括停机冻结、重大事件可不改人格、删除和历史、协调器从属、轻认知预算与降级、联合快照、分支隔离、虚拟身体、可见性和正式宿主暂缓。44 项世界决策原件不变，20 项地图决策逐行不变。

P0-02 使用 64×32 中心投影、固定镜头、整格碰撞、两房间传送、单物件脚点排序及手工 Tiled/JSON 样例，并具备 SQLite 事务与移动回执。原型合成 tick 增加全局 revision，正式地图 revision 和动态占用需另行区分。原型没有正式边缘墙、门状态寻路、家具片段排序、多角色预留、编译器或联合存档，原型测试只作为回归证据。

## 4. 实际实验

Linux、Python 3.12.14、jsonschema 4.26.0、SQLite 3.53.1。探针、日志、临时 SQLite 与上游参考文件位于忽略目录 .work/map-design-review/，不入 Git。以下命令均退出 0。

| 命令 | 结果 |
| --- | --- |
| `sha256sum -c -`、`git show b0b4acc:docs/design/Autolife-map-spec-v1.0.0-rc.1.zip \| sha256sum`、`unzip -t docs/design/Autolife-map-spec-v1.0.0-rc.1.zip` | SHA-256 吻合，CRC 全通过，六份文件。 |
| `curl -fsSL --max-time 15 https://raw.githubusercontent.com/mapeditor/tiled/v1.11.2/src/libtiled/isometricrenderer.cpp -o .work/map-design-review/isometricrenderer.cpp` | 确认 Tiled 等距对象坐标两轴均除 tileHeight。 |
| `curl -fsSL --max-time 15 https://raw.githubusercontent.com/mapeditor/tiled/v1.11.2/examples/isometric_grass_and_water.tmx -o .work/map-design-review/tiled-upstream.tmx` | 取得上游真实 TMX，独立解码 base64 + zlib 地面。 |
| `python3 .work/map-design-review/probe.py` | 27 组断言全通过，包含预期负例和反例。 |
| 原型根 `.venv/bin/python -m pytest -q tests --basetemp=.work/map-design-review-pytest` | 25 passed in 1.00s。 |

- 81 个正负格中心往返；三种半开边/顶点、1.75 倍缩放、2:1 CSS 比例和平移通过。3×2 图扩至 6×4，原点 (-2,-1)，旧 (0,0) 仍为原数据、数组索引为 [1][2]；越界须先拒绝再访问数组。
- 四次旋转还原不对称占地和阻挡、交互点 (2,1) 与 +X 面向。双向共边墙及闭门对称阻挡；开门 2 步，闭/锁门 4 步绕行，窄地图不可达。
- 两线程 SQLite 合成预留同一格只有一人获胜；占用状态下禁止交换；注入提交前故障，恢复两条原占用和一条预留。
- 合成家具后片与角色在 (12,8) 相交，前片与角色在 (-12,20) 相交。要求后片先于角色、前片晚于角色，单次绘制整个家具无法同时满足。
- 四次 Draft 2020-12 元校验（原版、修订版各两份），两个合法数据和四个常规负例通过预期断言。三个 rc.1 漏检输入在 rc.2 被拒绝。另记录 ragged 数组与悬空 GID 可通过 L1，依赖 L2/L3。
- Tiled 3×2 夹具 firstgid 4/8，GID [4,4,0,8,4,8] 归一为 [[1,1,0],[2,1,2]]；点 (48,16) 映射逻辑 (1,0,0) 与渲染像素 (96,32)。拒绝四个翻转/保留标志及范围外 GID。打乱 tileset 顺序后输出 SHA-256 一致，为 b294716cd8e641d253d0bf0237552837fde92f3c610624db35d2706d5e6bd321。
- 上游真实 TMX 解码 25×25 共 625 格，归一行 SHA-256 为 d2f61db3da94c37b02e2c7d6f2f8d5b1c9b20d1be98b48ae01c06e14b9714d29。样例无对象层，tileset 偏移为 (0,16)，此探针只验证地层解码，不宣称偏移渲染正确。[Tiled 源码](https://github.com/mapeditor/tiled/blob/v1.11.2/src/libtiled/isometricrenderer.cpp#L474) · [真实 TMX](https://github.com/mapeditor/tiled/blob/v1.11.2/examples/isometric_grass_and_water.tmx)

## 5. 待负责人决定及未验证事项

1. 定义多格排序的最低素材支持形状、遮挡构边/拆片、浮点及最大坐标范围，并固定 TS/Python 共享夹具。实际图形和移动端验证待正式渲染实现。
2. 冻结 Tiled 对象子集、锚点、偏移和外链策略，之后验证实际编辑器导出与 CI 重编译。当前没有正式编译器，未进行 Tiled GUI 往返。
3. 定义预留过期、同 tick 顺序、导航失效、命令载荷与 ACL、回执窗口及地图/实体版本边界。未测正式并发压力、饥饿、跨场景锁和感知越权。
4. 定义删除、归档和历史查询、跨库联合快照及回退。未触碰真实存档、真实认知状态或 DeepSeek API；未验证正式迁移、联合恢复或独立时间线部署。

本轮可归档并进入负责人复核。规范保持候选状态，P0 阶段门和上位开发阶段保留。
