# 实体系统 P0 设计状态

日期 2026-12-05（Europe/Berlin）。状态 **Proposed / Draft**，可提交独立设计复审。基准及场景冻结提交均为 `9d32e570955683b0b987d99d79813e05c1e1ea82`。开始时工作区干净，远端实体分支与 main 同 SHA，无实体分支独有成果；四个并行系统以独立草案复核。来源及 blob 清单见 [追踪表](ENTITY_DECISION_TRACEABILITY.md)。

## 交付与范围

- [系统及十项接口登记](../design/ENTITY_SYSTEM.md)。
- [数据](../design/ENTITY_DATA_CONTRACT.md)、[命令](../design/ENTITY_COMMAND_CONTRACT.md)、[十四组件](../design/ENTITY_COMPONENT_REGISTRY.md)。
- [三十项决策](../design/ENTITY_DECISIONS.md)，19 Inherited、7 Proposed、3 Reversible Default、1 Cross-system Pending。
- [P0–P6 验收](ENTITY_ACCEPTANCE.md) 与 [参考模型](../../prototypes/phaser-spike/tests/entity_review/entity_reference.py)、[48 例](../../prototypes/phaser-spike/tests/entity_review/test_entity_reference.py)、[八项注入](../../prototypes/phaser-spike/tests/entity_review/check_faults.py)。复用地图/场景同级原型目录 `prototypes/phaser-spike/tests/entity_review/`。

## 实际运行记录

Autolife Codex Cloud，Linux x86_64，Python 3.12.14、SQLite 3.53.1、jsonschema 4.26.0、Node 24.22.3、npm 11.19.1、TypeScript 5.8.3、pytest 9.0.3、Git 2.56.1、gh 2.46.0。实体探针只用标准库和合成内存状态；上游 Python 验证使用已安装的 jsonschema 或原型锁定依赖。缓存、历史工作树及测试输出隔离在原型 `.work/entity-review/`，均不入提交。下表命令除特别说明从仓库根执行。

| 命令 | 退出 | 实测结果 |
|---|---:|---|
| `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s prototypes/phaser-spike/tests/entity_review -v` | 0 | 48 通过，0 失败，分组 8/6/10/8/6/4/3/3 |
| `PYTHONDONTWRITEBYTECODE=1 python3 prototypes/phaser-spike/tests/entity_review/check_faults.py` | 0 | 8/8 检出。每次单开故障，子进程退出 1 且指定断言失败，对照退出 0 |
| `python3 prototypes/phaser-spike/tests/map_review/verify_docs.py` | 0 | 20 地图、44 世界、33 Tiled，既有审查和归档 |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py` | 0 | 27 组历史参考，脚本按冻结证据验证公开 Tiled 样本 |
| `npm exec --yes --package typescript@5.8.3 -- tsc ...` 首次 | 1 | 宿主默认 npm cache 路径不可写，重试改为工作区内 cache |
| `npm --cache prototypes/phaser-spike/.work/entity-review/npm exec --yes --package typescript@5.8.3 -- tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/entity-review/ts` | 0 | TypeScript 探针编译 |
| `node prototypes/phaser-spike/.work/entity-review/ts/coordinates.js prototypes/phaser-spike/tests/map_review/vectors.json` | 0 | 写出共享向量输出 |
| `python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/entity-review/ts/vectors.json` | 0 | 34 组 rc.3，含跨语言向量 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc2_probe.py` | 0 | 冻结历史夹具及预定反例 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_probe.py`，历史工作树 `c8ee03e` | 0 | 61 组 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc3_independent_probe.py`，同一历史工作树 | 0 | 25 项，含故意复现的历史缺口 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_probe.py` | 0 | 43 组，含 SQLite 注入及追踪 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_independent_probe.py` | 0 | 8 项独立扩展回归 |
| `python3 -m venv prototypes/phaser-spike/.work/entity-review/venv` 与其 pip `install -r prototypes/phaser-spike/server/requirements.lock` | 0 | 原型隔离依赖 |
| 原型根 `.work/entity-review/venv/bin/python -m pytest -q -p no:cacheprovider tests --basetemp=.work/entity-review/pytest` | 0 | 原有 pytest 收集 25 例通过；实体标准库套件独立运行 |
| 三个冻结 Schema 读取并执行 Draft 2020-12 `check_schema` | 0 | 3 个通过 |
| 新增 Markdown 相对链接、来源 blob、决策与案例计数；`git diff --cached --check`、冻结路径比较 | 0 | 见下文证据 |

冻结保护证据以 `git diff --cached --name-status 9d32e570955683b0b987d99d79813e05c1e1ea82` 验证只新增本模块文件；`git diff --cached --diff-filter=CDMRTUXB --exit-code 9d32e570955683b0b987d99d79813e05c1e1ea82` 无输出，退出 0。来源表逐条与基准和当前索引 blob 对照。仅文档、标准库原型脚本与合成测试，提交范围无正式代码、真实数据、存档或凭据。最终提交和草案 PR 由 Git 引用及 PR 交付记录标识。

## 待复核与工程开放条件

- **基础开放**：ACTION 可信绑定、角色控制与版本条件，MAP/SCENE 协同空间提交、TIME 有效序及 PERSISTENCE 基础故障恢复，RULES/应用最低授权投影。没有 G-S04A 时仅封闭合成测试。多设备令牌、回执保留及正式序列化须联审。
- **认知开放**：G-S04B/G-S05、完整认知来源授权及版本策略，资源侧信道、缺失过滤、实际六维消费与联合检查点。缺身体时的主循环约束、免费 API 适配与居民升级各由责任域验证。
- **高级能力**：稳定 actor_id 跨替换待 ACTION；身体需求、死亡、在途死亡、复活须 WORLD_RULES/ACTION/TIME；共享物处置须 SOCIAL/RULES，特殊空间容器与容器闭包须 MAP/SCENE/RULES；批量归档与迁移须 D04/D11 及 G-S07 联验。
- **发布**：回执/历史保留、联合恢复、迁移副本、失败回退及时间线隔离交 PERSISTENCE 与 TIME。实际运行规模、事务争用和持久场景恢复仍待工程测试。

实体参考模型使用状态复制模拟失败，不覆盖生产 SQLite 隔离、服务并发、完整 X1 实现、D09 退出队列、随机算法、所有内容源、缓存重定向或计时。上游历史探针只证明其对应参考用例。浏览器实机原型、真实 API/数据、生产数据库、正式 P1–P6 用例均未运行。独立复审应特别核对版本读写集合、跨域占用/承诺、授权投影及来源反馈；正式冻结与后续阶段由负责人另行批准。
