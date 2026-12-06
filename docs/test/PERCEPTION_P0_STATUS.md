# 感知 P0 状态

状态为 **Proposed / P0 Design Candidate**，提交独立草案供复核。完成领域设计、逐项追溯、接口登记、验收门和标准库参考断言。冻结、实施阶段及正式验证均待批准。

## 输入基线

远端 main 核验值与指定场景冻结基线相同，均为 `9d32e570955683b0b987d99d79813e05c1e1ea82`。指定提交是有效祖先（等于基准 HEAD）。候选分支从该提交建立。main 树中无并行感知候选。地图及场景依正式批准记录，世界依负责人确认版本；技术设计及 ADR-002 依其原状态，历史 RC 审查和探针用于追踪及复核，场景决议文件的 rc.1 页眉保留历史状态，194 项批准范围依正式冻结记录。未发现要求改动冻结文件的冲突。旧技术文档拟定信封/时间或历史 RC 描述有差异时，采用已批准的领域契约及规范性补充；ADR-006 实际通信待定。

| 输入文件 | 基准 Blob SHA | 来源章节或证据 |
| --- | --- | --- |
| `AGENTS.md` | `829a2bc948cbf7d67247908f4e3fd8110ae7ddbf` | 范围、文件、交付 |
| `docs/TECHNICAL_DESIGN.md` | `8bf8421a0792135a87d0062f4aa1b27232cade8a` | §1–17，重点 §2–8、§11–12 |
| `docs/REPOSITORY_LAYOUT.md` | `f7784304800216f58ce23e84ae0cf313532c9960` | 目录责任、P0、数据规则 |
| `docs/design/WORLD_ARCHITECTURE.md` | `9c5b9813de676c59f5055f099026e3c8223c1cf8` | §2–8、§10–11 |
| `docs/design/MAP_SYSTEM.md` | `980a72122dc6e5db44f06b1aca137db60ab77349` | §1–6、最终负责人批准 |
| `docs/design/MAP_DATA_CONTRACT.md` | `fecc056099655dbae7d5fc075c88deb285c481b6` | §1–8 |
| `docs/design/MAP_COMMAND_CONTRACT.md` | `52b1706fee08cd7a4884dbaaf90ae4f7e9a1d14f` | §1–4，M07–M10 |
| `docs/design/SCENE_SYSTEM.md` | `fd5672c6efe9881a2e84f3d9177e5df58fc57a05` | S07、S08、S09、S10 及规范性补充 |
| `docs/design/SCENE_DECISIONS.md` | `d4cb83a2531f777f609fd76cc604e29d4b85e6b5` | S01–S10，重点 S0701–S0922 |
| `docs/design/SCENE_DATA_CONTRACT.md` | `439fdec892221745dc2e94fddfc826a34fb4ed93` | §1–7，权威与引用 |
| `docs/design/SCENE_COMMAND_CONTRACT.md` | `aa43cec94ada3139aad021509a0663d1a607ddc4` | §1–7，授权视图与六元键 |
| `docs/design/SCENE_REVIEW_RESOLUTION.md` | `585aa47af9bd2d36c2ffd982c27169bd59f0bf75` | D01–D14、X1、R06/R07/R10/R11/R12/R15/R16 |
| `docs/test/MAP_ACCEPTANCE.md` | `7d0e32aef777ab3a27954f6daa989fc6e08cca7d` | 阶段及 rc.3 向量 |
| `docs/test/SCENE_ACCEPTANCE.md` | `6d184a2926eadb180983eacd98eb6a0d7f010786` | §1–5，G-S04A/B、G-S05、G-S06 |
| `docs/releases/SCENE_SYSTEM_V1.0.0_FREEZE.md` | `c070be7e7804a4a7af92e767a4901a3a901743fe` | 正式基线、范围、阶段门 |
| `docs/adr/ADR-002-game-framework.md` | `1d43815b505f61437013925a7fee277a105d32b9` | 预研与架构边界 |
| `contracts/map.schema.json` | `18b587b1dd36414d4aca09e6ff3736f5ad06b5fa` | 正式 JSON Schema 结构与属性边界 |
| `contracts/map_object.schema.json` | `5c184fc8d05a435ded6b73643356efd5f354cb97` | 正式 JSON Schema 结构与属性边界 |
| `contracts/scene.schema.json` | `e453c6700d1eae6e0c4cffc6c5abee15fab35e4e` | 正式 JSON Schema 结构与属性边界 |
| `docs/test/MAP_DESIGN_REVIEW.md` | `c56f504c49e5b98abcfd2c061bb21483264e6f73` | 历史审查或合成探针，参考范围与夹具 |
| `docs/test/MAP_DESIGN_REVIEW_FINAL.md` | `392954a0d2d07a9e93b1805be102535db89f7be8` | 历史审查或合成探针，参考范围与夹具 |
| `docs/test/SCENE_RC4_INDEPENDENT_REVIEW.md` | `fa0c12fdbfe7aea134fc7d59edbb20114527c4d3` | 历史审查或合成探针，参考范围与夹具 |
| `docs/test/SCENE_RC4_REVISION_REPORT.md` | `436261668384426f1fca11a9ed158eea69c7b665` | 历史审查或合成探针，参考范围与夹具 |
| `docs/test/SCENE_RC4_TRACEABILITY.md` | `b11ddcaaa008e5a92ebb8374588390d3927583ac` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/map_review/legacy_probe.py` | `f76132e71fdcefc0a70a7e68e2c65da484e86eb8` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/map_review/rc3_probe.py` | `67a9946b099b375cab4f9500dd33493606a971c2` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/map_review/verify_docs.py` | `491c7afb0982a3b179f31229e30784c3aef5b27d` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/scene_review/rc2_probe.py` | `f1464fc5e978e9ede0802629b829aad9c6cf803b` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/scene_review/rc3_independent_probe.py` | `af7a0c760496fcc14d454ac38485148435ea9336` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/scene_review/rc3_probe.py` | `301b710412182bd728f7ff278e02f5ca1b23b56b` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | `2897dc16227dbeb1039645d424da06055206c713` | 历史审查或合成探针，参考范围与夹具 |
| `prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | `0b93da77a794d35d67e3d4dab64ac710c428388f` | 历史审查或合成探针，参考范围与夹具 |

## 交付与验证

- [系统](../design/PERCEPTION_SYSTEM.md)、[决策与逐项追溯](../design/PERCEPTION_DECISIONS.md)、[PI-01–PI-11](../design/PERCEPTION_INTERFACE_REGISTER.md)、[验收](PERCEPTION_ACCEPTANCE.md) 和本状态。
- [参考运行说明、模型和测试](../../prototypes/phaser-spike/tests/perception_reference/README.md)，结项候选归入 Phaser 原型测试目录，模型继续以标准库独立运行。
- Python 3.12.14 标准库，零新增依赖。执行 `python3 -B -m unittest discover -s prototypes/phaser-spike/tests/perception_reference -v`，退出 0，66 个用例通过，失败 0。几何 14、权限 13、知识 8、缺失 9、事件 9、生命周期 7、安全与容量 6。
- 配对世界验证隐藏状态差异不改变公开观察正文/数量、版本、ETag、游标、错误、路径、预取、资源和回执。另验真实物理结果可不同且不带隐藏身份。墙角、负坐标、撤权及失 ACK 均有独立反例。
- 候选差异只添加本交付八个文件。Git 差异检查及路径核验覆盖全部基线已跟踪文件，生产、冻结 Schema、历史和原型均无修改。历史探针用作设计依据，本轮执行本域参考套件。

## 冻结前复核与工程边界

1. MAP/ENTITY 复核逻辑边/格/表面注册、未知属性默认、披露粒度与版本一致性。
2. RULES/应用/ADR-006 复核字段及派生授权、授权快照竞态、缓存分区、撤权传播、实际网络通信和计时侧信道。
3. ACTION/TIME 复核主动及特殊能力执行、权限取得、范围精度成本、冷却、有效时刻及停机白名单。
4. PERSISTENCE/COGNITION_BRIDGE 复核一致性读取、真实并发故障、六元义务、Inbox/ACK、人格文件、联合恢复及 W-041。
5. SCENE/CONSTRUCTION/SOCIETY 复核动态创建、删除、恢复衔接、实际社会分享和组织权限。
6. 对照冻结门进行独立复核并提交负责人批准。正式权限、真实事件桥、真实模型预算、调用计费、生产时延/容量、长期运行、正式删除与恢复均 NOT RUN。

主要风险为隐式泄露（元数据、缓存、取回、时间）、投递竞态及跨域语义漂移。合成结果仅证明候选语义的有限向量。接口未满足时关闭相关正式功能；P0 候选本身可独立评审。
