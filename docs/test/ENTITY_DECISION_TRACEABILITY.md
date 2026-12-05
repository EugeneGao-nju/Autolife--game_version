# 实体决策追踪与来源

状态 **Draft**。基线为 `9d32e570955683b0b987d99d79813e05c1e1ea82`（本轮远端 main 与场景冻结提交）。下表各源采用该提交的 blob。并行草案单独记录，保持原分支。

| 基线路径 | Blob SHA | 适用约束 |
|---|---|---|
| `AGENTS.md` | `829a2bc948cbf7d67247908f4e3fd8110ae7ddbf` | P0 原型隔离、真实数据、交付 |
| `docs/REPOSITORY_LAYOUT.md` | `f7784304800216f58ce23e84ae0cf313532c9960` | P0 固定目录 |
| `docs/TECHNICAL_DESIGN.md` | `8bf8421a0792135a87d0062f4aa1b27232cade8a` | R01–R12、ADR-003–008、阶段门 |
| `docs/adr/ADR-002-game-framework.md` | `1d43815b505f61437013925a7fee277a105d32b9` | 仅 P0 原型、判定逻辑与渲染隔离 |
| `docs/design/WORLD_ARCHITECTURE.md` | `9c5b9813de676c59f5055f099026e3c8223c1cf8` | W-001–044、R-001–010 |
| `docs/design/MAP_SYSTEM.md` | `980a72122dc6e5db44f06b1aca137db60ab77349` | D01–D20、R-M01–05，重点 R-M03/04 |
| `docs/design/MAP_DATA_CONTRACT.md` | `fecc056099655dbae7d5fc075c88deb285c481b6` | §1–8，定义、位置、版本与恢复 |
| `docs/design/MAP_COMMAND_CONTRACT.md` | `52b1706fee08cd7a4884dbaaf90ae4f7e9a1d14f` | §1–4、M07–M10 |
| `docs/design/TILED_COMPATIBILITY.md` | `3e0cc47ad8f97c3c215247e29107685b2ad780ec` | F01–F33，重点 F24–26 |
| `docs/design/SCENE_SYSTEM.md` | `fd5672c6efe9881a2e84f3d9177e5df58fc57a05` | S01–S10、D01–14、X1 |
| `docs/design/SCENE_DATA_CONTRACT.md` | `439fdec892221745dc2e94fddfc826a34fb4ed93` | 空间、通行、运行、归档、历史、版本 |
| `docs/design/SCENE_COMMAND_CONTRACT.md` | `aa43cec94ada3139aad021509a0663d1a607ddc4` | 内部条件、授权投影与回执 |
| `docs/design/SCENE_REVIEW_RESOLUTION.md` | `585aa47af9bd2d36c2ffd982c27169bd59f0bf75` | D04/D09/D10/D11/D12/D13、X1、R06/R07/R10/R14 |
| `docs/design/SCENE_DECISIONS.md` | `d4cb83a2531f777f609fd76cc604e29d4b85e6b5` | 180 个 S 编号及 D01–D14 |
| `docs/test/MAP_ACCEPTANCE.md` | `7d0e32aef777ab3a27954f6daa989fc6e08cca7d` | T01–39，重点 T29–39 |
| `docs/test/SCENE_ACCEPTANCE.md` | `6d184a2926eadb180983eacd98eb6a0d7f010786` | G-S01–08、G-S04A/B、SC-01–22、RC2/RC3 用例 |
| `docs/test/MAP_DESIGN_REVIEW_FINAL.md` | `392954a0d2d07a9e93b1805be102535db89f7be8` | M01–M13、最终地图复验 |
| `docs/test/MAP_DESIGN_REVIEW.md` | `c56f504c49e5b98abcfd2c061bb21483264e6f73` | 地图独立审查历史 |
| `docs/test/SCENE_DESIGN_REVIEW_INDEPENDENT.md` | `346d45c538ee4ced9f7bb97fc248889f13d7c7fe` | 初始独立审查 |
| `docs/test/SCENE_RC2_INDEPENDENT_REVIEW.md` | `6511a687124301ccdb944f22e2c0025e6757c958` | 历史反例与回归 |
| `docs/test/SCENE_RC3_INDEPENDENT_REVIEW.md` | `026e1357f0b0749e1a5c42fa2a943e3e75caeff3` | X1–X4、R08/R10/R12/R13、N03/N05 |
| `docs/test/SCENE_RC4_INDEPENDENT_REVIEW.md` | `fa0c12fdbfe7aea134fc7d59edbb20114527c4d3` | 冻结前独立复验 |
| `docs/test/SCENE_RC4_TRACEABILITY.md` | `b11ddcaaa008e5a92ebb8374588390d3927583ac` | 全部 194 决策到验收 |
| `docs/releases/SCENE_SYSTEM_V1.0.0_FREEZE.md` | `c070be7e7804a4a7af92e767a4901a3a901743fe` | 负责人批准、独立报告、后续阶段门 |
| `contracts/map.schema.json` | `18b587b1dd36414d4aca09e6ff3736f5ad06b5fa` | 模板引用和局部坐标 |
| `contracts/map_object.schema.json` | `5c184fc8d05a435ded6b73643356efd5f354cb97` | 不可变定义与扩展容器 |
| `contracts/scene.schema.json` | `e453c6700d1eae6e0c4cffc6c5abee15fab35e4e` | D14、版本、作用域、墓碑、通行与队列 |

## 兼容性复核

| 冻结族 | 本模块采用及保留方式 | 对应关系 |
|---|---|---|
| 世界 W-001–006、030–036 | 归属树与通行分离，模板、结构化建设与历史；连续空间和蓝图规则仍由上游提供 | E-D07–09、17、22、24、25、27；E-I01/02/09 |
| 世界 W-007–023 | 权威时间、停机、原主循环、分层法则、轻量身体、独立控制和 A1/A2/A3 | E-D01–06、10、20、21、29；E-I03–05/08/10 |
| 世界 W-024–029、037–044 | 感知和认知写入权限、来源区分、档案、联合恢复、单宿主与多端 | E-D18/19/23/25/26/28；E-I06–08 |
| 地图 D01–D20、R-M01–05、Tiled F01–33 | 使用冻结定义/导入、整数格及旋转，保留渲染、剖面、Tiled 及坐标算法；新增组件语义在 L2/L3 复验，F24–26 引用仍由上游解析；不介入镜头、格式适配、路径、墙边 | E-D07–11/22/23/28；T29–39、M07–M10 |
| 场景 S01–S04 | 保留 4 级归属、真实 Scene 位置、模板映射、通行图/隐藏性、有效时间、在途和抽象 Transit 不可交互 | E-D10/22/23/27/28；E-I01–04 |
| 场景 S05–S06、D04/D11 | 三级运行、D04 独立归档事件、全闭包与全员匹配、原身份复苏、无自动召回；停机无生活重算 | E-D20/24–26；AT-E05/06 |
| 场景 S07–S09、R07/R14 | 六权、制度、可见投影、生命周期与观察分离、可见缺失与历史；场景环境和宏观图不由 ENTITY 改写 | E-D17–19/25/29；G-S04A/B、G-S05 |
| 场景 S10、R06/R10、X1 | 条件、同库原子提交及回执，六维投递、游标和独立联合恢复 | E-D23/28；G-S03/06/08 |
| 场景 D01–D03/D05–D08/D14 | 秘境创建、魔法破裂、类型配对及场景迁移扩展保持场景权威；ENTITY 只提供已核对的实体及关联 | E-I02/03；RC3-02/03/05/10 |
| 场景 D09/D10/D12/D13、X1 | 全部退出承诺、源和独占应急格、随机有效候选、有效顺序优先级及单提交；冻结占用、额度及结算水位不可被容器/身体写破坏 | E-D22–24；RC3-01–06；AT-E04/06 |

上表按职责覆盖 44 项世界、20 项地图、33 项 Tiled、180 项 S 决策及 14 项补充。无实体写入面的条目由已冻结上游验收维持，逐条证据沿用 [场景 194 项追踪](SCENE_RC4_TRACEABILITY.md)、[世界决策](../design/WORLD_ARCHITECTURE.md)、[地图规范](../design/MAP_SYSTEM.md) 和 [Tiled 矩阵](../design/TILED_COMPATIBILITY.md)。

## 并行草案复核

| 独立分支 SHA 与文件 | 接口对应与剩余联审 |
|---|---|
| `308d5c6950832e0f90ba7849de7f1a4dc1296afa` CONSTRUCTION_INTERFACE_REGISTER.md CI-03/06/07 | E-I09/05/07：复用库存、闭包、位置与授权；消耗原子事务、版本集合待联验。 |
| `2f97adfe1ec656b188af654c76550d682eb6d0fa` PERCEPTION_INTERFACE_REGISTER.md PI-02/04/08 | E-I07/05/08：提供实际足迹、墓碑和来源，不以占用证明披露；快照及授权投影待联验。 |
| `7e9f1c295f141815b09fe0a836e60ee6c31b03a2` SOCIETY_INTERFACE_REQUIREMENTS.md SOC-I01/04/09/10/11 | E-I10/05/02/01/03：共享权、冻融、法则及控制对齐；正式身份/权限字段、撤权保障及居民升级待联验。 |
| `6d6f3f0f01945df8bce48280de8ea999b879ca2b` WORLD_RULES_COMMAND_CONTRACT.md WR-I02/I06 | E-I05/07：信赖绑定及分级法则，审计与授权投影；共同复核有效期、权限来源和身体法则。 |

四份并行候选未进入当前 main。接口方向已对照，未进行已实现系统联调。

## 实体决策正向索引

下表数据、命令、组件、系统分别指向 [数据](../design/ENTITY_DATA_CONTRACT.md)、[命令](../design/ENTITY_COMMAND_CONTRACT.md)、[组件](../design/ENTITY_COMPONENT_REGISTRY.md)、[系统](../design/ENTITY_SYSTEM.md)。验收编号详见 [决策登记](../design/ENTITY_DECISIONS.md) 及 [验收](ENTITY_ACCEPTANCE.md)。

| 决策 | 数据/命令/设计锚点 | 接口 | 验收 |
|---|---|---|---|
| E-D01 | 数据 §主键与版本／命令 §信封 | 03,08 | 01.01 |
| E-D02 | 系统 §参与者／数据 §主键 | 03,05 | 01.02 |
| E-D03 | 系统 §生命周期／命令 bind | 03,08 | 05.03 |
| E-D04 | 数据 §主键／命令 bind | 03,06 | 01.03,01.04 |
| E-D05 | 系统 §生命周期／命令 bind | 03,05 | 05.03 |
| E-D06 | 数据 §主键／命令 bind | 03 | 01.07,01.08 |
| E-D07 | 组件登记／命令 update | 01,09 | 02.01 |
| E-D08 | 数据 §导出／命令 migrate | 01,09 | 02.05 |
| E-D09 | 组件登记／命令 update | 01,09 | 02.02,02.03,02.04 |
| E-D10 | 组件 Body／命令 bind | 01,03 | 01.05,02.06 |
| E-D11 | 数据 §位置／命令 transfer | 01,09 | 03.01 |
| E-D12 | 数据 §位置／命令 transfer | 06,09 | 03.03,03.04,03.05 |
| E-D13 | 数据 §位置／组件 Item | 05,09 | 03.07 |
| E-D14 | 数据 §位置／命令 transfer | 06,09 | 03.07 |
| E-D15 | 数据 §位置／组件 Item | 07,09 | 03.01,03.02 |
| E-D16 | 数据 §位置／命令 delete | 06,10 | 03.09 |
| E-D17 | 数据 §位置／命令 transfer | 05,10 | 03.02,03.08 |
| E-D18 | 数据 ContentRef／命令 map | 07,08 | 07.01,07.02 |
| E-D19 | 系统 §认知／命令 delete | 07,08 | 07.03 |
| E-D20 | 组件 Body／系统 §生命周期 | 04,05 | 05.04 |
| E-D21 | 组件 Body／系统 §生命周期 | 05 | 05.05 |
| E-D22 | 数据 §位置／命令 §空间 | 01,02 | 04.01–08 |
| E-D23 | 命令 §信封与空间 | 02,03,06 | 03.10,08.03 |
| E-D24 | 系统 §生命周期／命令 freeze | 02,04,10 | 06.01–04 |
| E-D25 | 数据 EntityHistory／命令 delete | 06,07 | 05.01,05.02 |
| E-D26 | 数据 §导出／命令 copy | 06,08 | 01.06,05.06 |
| E-D27 | 数据 WorldScope／命令 transfer | 02,06 | 03.06 |
| E-D28 | 数据 §主键／命令 §信封 | 03,06,07 | 08.01–03 |
| E-D29 | 命令 §信封及能力表 | 03,05,10 | 01.08,05.04,06.03 |
| E-D30 | 验收 §P0 | 01–10 | 01–08 |

## 反向索引

数据和命令的反向查找按上表第二列。按验收组反查：AT-E01 身份 E-D01/02/04/06/10/26/29；AT-E02 组件 E-D07–10；AT-E03 容器 E-D11–17/23/27；AT-E04 空间 E-D22；AT-E05 生命周期 E-D03/05/20/21/25/26/29；AT-E06 归档 E-D24/29；AT-E07 映射 E-D18/19；AT-E08 权限及世代 E-D23/28。E-D30 贯穿全部八组。

| 接口 | 决策 |
|---|---|
| E-I01 | E-D07、E-D08、E-D09、E-D10、E-D11、E-D22、E-D30 |
| E-I02 | E-D22、E-D23、E-D24、E-D27、E-D30 |
| E-I03 | E-D01、E-D02、E-D03、E-D04、E-D05、E-D06、E-D10、E-D23、E-D28、E-D29、E-D30 |
| E-I04 | E-D20、E-D24、E-D30 |
| E-I05 | E-D02、E-D05、E-D13、E-D17、E-D20、E-D21、E-D29、E-D30 |
| E-I06 | E-D04、E-D12、E-D14、E-D16、E-D23、E-D25、E-D26、E-D27、E-D28、E-D30 |
| E-I07 | E-D15、E-D18、E-D19、E-D25、E-D28、E-D30 |
| E-I08 | E-D01、E-D03、E-D18、E-D19、E-D26、E-D30 |
| E-I09 | E-D07、E-D08、E-D09、E-D11、E-D12、E-D13、E-D14、E-D15、E-D30 |
| E-I10 | E-D16、E-D17、E-D24、E-D29、E-D30 |
