# P0-02 Phaser 原型独立工程审查

- 审查日期：2026-12-04
- 对象：[PR #1](https://github.com/EugeneGao-nju/Autolife--game_version/pull/1)，`spike/p0-02-phaser`
- 审查提交：`ff033b84dd769950f135927aea66d297a1a33ab1`
- 比较基线：`cfcb05f4f544f4075208de045a90d480bb2c9d2b`，审查时远端 `main`
- 审查范围：4 个提交涉及的全部 18 个文件；本次只新增审查报告，应用、依赖、CI 和远端 PR 内容未修改。

## 结论

原型达到了两房间、浏览器交互和合成世界持久化的基本 P0 验证目标。复测确认关闭浏览器后，同一个 FastAPI 进程仍能写入新事件。故障注入发现一次写入异常可永久停止该进程的后台调度，API 仍可读取旧状态。模拟恢复旧快照时，浏览器也会丢弃成功返回的低修订号数据并清除故障提示。建议保留 Phaser 为 Web 候选，正式工程准入前处理调度恢复、重连协议和依赖告警。ADR-002 仍是待批准的草案。

## 文件与仓库规范

按合并基线、PR head 和逐提交路径核查，计数如下。范围内没有新增顶级目录，正式 `client/`、`server/`、`assets/` 和 `tests/` 中没有原型实现。预研 workflow 放在既有 `.github/workflows/`，符合 `AGENTS.md` 的 P0 例外。

| 位置 | 逐文件覆盖 |
| --- | --- |
| 仓库 CI、文档（3） | `.github/workflows/p0-02-phaser.yml`、`docs/adr/ADR-002-game-framework.md`、`docs/test/P0-02-PHASER-SPIKE-REPORT.md` |
| 原型入口和素材（4） | `README.md`、`assets/world.json`、`assets/study.tiled.json`、`assets/diamond.png` |
| 原型客户端（6） | `client/index.html`、`client/main.ts`、`client/package.json`、`client/package-lock.json`、`client/tsconfig.json`、`client/vite.config.ts` |
| 原型服务端（3） | `server/main.py`、`server/requirements.in`、`server/requirements.lock` |
| 原型测试（2） | `tests/browser.mjs`、`tests/test_world.py` |

- 18 个变更文件的 SHA-256 各不相同。两份地图有意重复书房尺寸与两处墙格，以比较格式。Python 输入清单与传递依赖锁文件职责不同。
- 路径通过模块位置、仓库相对路径或环境参数解析。回环 URL 和默认端口是服务配置，`index.html` 的 `/main.ts` 是 Vite URL。未发现硬编码盘符、用户主目录或云工作区绝对路径。单机测试硬编码端口对并发隔离有影响。
- 核对提交树、PR 历史路径、忽略规则和常见密钥签名。发现的二进制文件只有 244 字节的 64×32 RGBA 占位 PNG。可见认知记录是合成内容，未发现提交的数据库、缓存、构建产物、凭据或私人存档。签名搜索针对文本和常见格式，无法证明所有类型的敏感数据均不存在。素材来源有记录，授权声明见下方低风险项。
- `git diff --check origin/main...HEAD` 退出 0。审查前工作区干净。审查后仅本报告是新增未暂存交付物，测试输出留在原型忽略路径内。

## 问题与修复建议

本节记录原始审查基线，当前修复状态见文末。严重程度按修复优先级划分。高表示影响可靠运行或需优先更新的依赖风险；中表示在扩展、异常恢复或复现时有明确影响；低表示工程卫生或原型测试韧性。

| 编号 | 严重程度与证据类别 | 具体位置 | 影响与修复建议 |
| --- | --- | --- | --- |
| R01 | 高 · 故障注入确认 | `server/main.py:76–101`、`:107–111` | `simulate()` 的任一未处理异常结束 task，无监督、重试或运行状态反馈。注入一次 `OperationalError` 后移除故障，调度仍停止；世界读取成功，关闭 lifespan 时才传播异常。为可恢复数据库错误加有界退避和日志，记录最近成功 tick，持久检查失败时将服务标为降级或由宿主重启。补写故障解除后继续推进的测试。 |
| R02 | 高 · 公告与受影响版本已核对 | `client/package.json:18`、`client/package-lock.json:1164` | Vite 7.3.1 被 npm 全依赖审计列为高风险包，含开发服务器文件访问等公告。默认回环绑定限制网络暴露，静态生产包与开发服务器的影响面不同。升级到覆盖当前全部公告的兼容版本并重锁、复跑测试。开发服务器保持本地使用，且可把 Vite 文件允许范围收窄至客户端和所需素材。[Vite 公告示例](https://github.com/advisories/GHSA-p9ff-h696-f583) |
| R03 | 中 · 浏览器复现 | `client/main.ts:47–59`、`:153–166` | 修订号全局单调的假设在切换数据库或恢复旧快照时失效。模拟掉线后让 API 返回较低修订号，浏览器收到至少三次成功答复仍显示旧房间，同时清除断线提示。为世界实例或数据库代际增加标识，使排序仅比较同一代际；区分请求成功和状态接收，并补恢复测试。同库正常重启不触发该缺陷。 |
| R04 | 中 · 静态确认，争用程度未测 | `server/main.py:18–26`、`:76–86`、`:107–111` | 轮询读也启动 `BEGIN IMMEDIATE` 并争用写入预留锁，调度在事件循环内同步调用 SQLite。锁等待可能阻塞同进程请求及关闭处理。用独立只读路径读取快照，写入留在显式事务，把阻塞 I/O 放到受控工作线程，再测并发轮询与调度写入。 |
| R05 | 中 · 静态确认 | `server/main.py:48–73`、`:114–151` | 认知 ID 在同库可去重，但重试返回当前世界而非原始操作结果，且只校验事件类型；移动只校验当前场景，无请求 ID 或预期位置版本，同场景旧请求仍可能在后续位置合法。正式 API 应记录请求指纹和原操作结果，为移动引入动作 ID 与预期修订，并为认知事件绑定 run、材料及来源，测试重复、冲突和乱序。 |
| R06 | 中 · 静态确认 | `client/main.ts:86–123`、`:147–150`、`server/main.py:12–13`、`:126–136`、`tests/test_world.py:66–80` | 直接 JSON 决定碰撞与出口，Tiled 可独立决定墙的呈现。当前样例由测试约束一致；运行时没有地图契约校验，Tiled 缺少图层时可能退回直接绘制，尺寸不符时直接索引图层单元，目标出生点也未检查地图边界。指定单一地图源和导入验证，校验尺寸、GID、门户和出生点，加载失败时保留原场景并显示原因。 |
| R07 | 中 · 测试盲区已核对 | `tests/browser.mjs:90–130`、`:139–171`、`docs/test/P0-02-PHASER-SPIKE-REPORT.md:27–33` | 两个遮挡像素均在直接 JSON 书房测量。Tiled 只断言地板像素和碰撞请求反馈，碰撞由后端直接 JSON 决定，无法独立证明 Tiled 墙渲染正确。重启使用 SIGTERM，关闭浏览器后以关闭前读数为基线，未单独取浏览器退出后的第一笔状态。补 Tiled 墙像素及遮挡测试、退出后基线与同 PID 断言，并分别增加故障和掉线用例。 |
| R08 | 中 · 公告与受影响版本已核对 | `client/package-lock.json:880`、`server/requirements.in:3`、`server/requirements.lock:14` | esbuild 0.27.7 有 Windows 开发服务器相关低风险公告，修复版本为 0.28.1；应随上游兼容升级并重新审计。pytest 9.0.2 有 Unix 本地默认临时目录公告，修复版本为 9.0.3。项目 CI 已传入原型内 `--basetemp`，仍应升级锁定版本，覆盖开发者直接运行 pytest 的场景。[esbuild 公告](https://github.com/advisories/GHSA-g7r4-m6w7-qqqr) · [pytest 公告](https://github.com/advisories/GHSA-6w46-j5rx-g56g) |
| R09 | 低 · 静态确认 | `server/requirements.lock:1–18`、`.github/workflows/p0-02-phaser.yml:15–41` | Python 已锁定直接和传递版本，但无工件哈希、锁生成命令和运行/测试依赖边界。CI 使用可变 Action 标签和随镜像滚动的 Chrome。记录锁生成与更新步骤，按正式交付要求分离并启用哈希核验，固定 Action SHA 并记录浏览器实际版本。 |
| R10 | 低 · 静态确认 | `tests/browser.mjs:9–12`、`:18–40`、`:76`、`:118–121` | 测试固定端口，健康探测只检查 2xx；端口已被占用时有碰到其他进程的可能。浏览器 JS 异常只记录；地图标记出现与像素完成绘制可能跨帧。使用会话独占端口、验证服务实例身份、让未预期页面异常导致失败并等待像素条件成立。 |
| R11 | 低 · 来源记录已核对，授权待确认 | `prototypes/phaser-spike/README.md:41–43`、`assets/diamond.png` | 文档记录占位瓦片由任务程序生成且无第三方源，PR 没有明确写明素材再分发许可或提供生成脚本。公开发布前补充素材许可及可复现生成方式；保留原有来源声明。 |

## 已验证的架构与测试事实

- **生命周期。** FastAPI lifespan 启动后台调度，浏览器仅查询及提交移动请求。独立复跑看到 Chromium 关闭后同一 Uvicorn 进程仍从 tick 3 推进到 6，revision 达到 25。代码没有依赖连接数、浏览器帧率或前端心跳推进。宿主停止后，代码中没有停机补算机制。
- **SQLite。** 每次写入的加载、校验、认知事件登记和世界 JSON 修订在同一事务内。事件用主键消重，失败时连接上下文回滚。额外注入保存失败后，原世界未改变、同 ID 可重试并成功，证明事件登记未被部分提交。四线程同 ID 测试只应用一次，异类同 ID 被拒。正常停止再启动保留 revision 18、走廊位置、书目及睡眠状态。
- **地图与交互。** 10×10 逻辑网格与 64×32 菱形参数经过比对。等距投影和点击反算采用同一原点及半瓦片尺寸，服务器限制边界、曼哈顿距离和墙格。两房间是同一场景类的独立实例；切换在服务端同一事务更新房间和出生点，Phaser 渲染随响应切换。已实测两方向通行和模拟触摸回程。遮挡证据限于同尺寸矩形样例及直接 JSON 路径。
- **认知映射。** 合成 BROWSE、APPRAISE、CONSOLIDATE 的书目、阅读和睡眠文本变化经过浏览器断言。未实现独立角色行为动画、持续睡眠状态机或真实认知适配。未发现外部认知请求。
- **测试分层。** Python 用例直接调用应用函数，覆盖领域判断和实际 SQLite；Playwright 通过实际 HTTP 与生产预览覆盖主路径。故障注入和重连场景属于本次审查探针，尚未纳入仓库自动化回归。历史 CI 对审查提交的核验成功。[GitHub Actions 运行](https://github.com/EugeneGao-nju/Autolife--game_version/actions/runs/47357311272)

## 依赖、许可证和扫描证据

| 范围 | 已核对结果 |
| --- | --- |
| 前端 | Phaser 3.90.0、Vite 7.3.1、esbuild 0.27.7 为 MIT；TypeScript 5.8.3、Playwright 1.58.2 为 Apache-2.0。`package-lock.json` 72 个包条目全部有完整性值，许可证字段分布为 MIT 67、Apache-2.0 3、ISC 1、BSD-3-Clause 1。 |
| 后端 | FastAPI 0.135.1、Pydantic 2.14.4、pytest 9.0.2 为 MIT；Uvicorn 0.41.0、Starlette 1.10.0 为 BSD-3-Clause。18 个已锁定包的已装元数据另含 BSD-2-Clause、PSF-2.0 和 Apache-2.0 OR BSD-2-Clause。Python `pip check` 退出 0。 |
| 安全 | npm 全量审计退出 1，两个受影响包（一个高、一个低），仅生产依赖审计退出 0。pip-audit 2.10.1 退出 1，报告中的两条 pytest 命中具有同一公告 ID，计为一个独立公告。扫描基于审查时的数据库，未复现这些依赖漏洞。 |
| 分发 | 已读锁文件及已安装 Python 元数据，未逐项法律核查，也未检查产物是否保留全部第三方通知。正式分发前生成依赖清单及许可证通知，核对 Chromium/Chrome、宿主 SQLite 和前端 bundle 的分发边界。 |

## 复测记录

运行环境为 Linux x86_64、Node 24.22.3、npm 11.19.1、Python 3.12.14、SQLite 3.53.1、Chromium 156.0.8078.79。主复测使用已安装的锁定依赖，干净安装由审查提交的历史 CI 支持。下列命令在原型根执行。

| 命令或探针 | 退出状态与结果 |
| --- | --- |
| `.venv/bin/python -m pytest -q tests --basetemp=.work/review-pytest` | 0，4 passed in 0.22s |
| `npm --prefix client run build` | 0，类型检查通过，Vite 2.94 秒；主 JS 1,212.48 kB，gzip 334.29 kB。有大 chunk 提示。 |
| `SPIKE_CHROMIUM="$(command -v chromium)" npm --prefix client test` | 0，墙碰撞、两个遮挡像素、双向通行、认知 UI、正常重启和关闭浏览器后推进均通过。 |
| `npm --prefix client --cache "$PWD/.work/npm" audit --json` | 1，Vite 和 esbuild 有公告。 |
| `npm --prefix client --cache "$PWD/.work/npm" audit --omit=dev` | 0，当前公告库未返回生产 Node 依赖命中。 |
| `python3 -m pip --python .venv/bin/python check` | 0，无损坏的依赖关系。 |
| `.work/review-audit-venv/bin/pip-audit --disable-pip --no-deps --cache-dir .work/review-pip-audit-cache -r server/requirements.lock` | 1，pytest 告警，见 R08。 |
| `.venv/bin/python -` 配合内联故障注入探针 | 0，模拟 SQLite 写失败，验证事务回滚和同 ID 重试；另验证调度停止后未自动恢复。探针退出 0 表示成功观测预期缺陷。 |
| `node --input-type=module -` 配合 Playwright 内联重连探针 | 0，在 Vite 预览里模拟 API 先返回 revision 100、断线、再以另一房间返回 revision 0；至少三次成功轮询后 UI 仍停留在旧房间并清除断线提示。 |

## 未验证与推测

- **未验证。** SIGKILL 时的提交边界、实际磁盘 I/O 故障与损坏恢复、SQLite 备份恢复和迁移、多进程调度、长期运行/压力上限；本次异常来自受控注入。
- **未验证。** Tiled 编辑器往返导出、非样例地图及多格遮挡、窄屏实体手机、工作集和帧率、Android 封装、Godot 运行对照。真实认知数据和生产宿主未接入。
- **推测风险。** 规模扩大后，写入锁争用、500 ms 全量轮询、单文档世界状态和事件表持续增长可能成为瓶颈。尚无压测或长期运行数据支持容量结论。两个房间以同一固定样式构造，未来复杂地图的渲染排序与内容维护成本仍无法由此样例推定。

## 距离正式游戏工程

1. **世界、应用与宿主。** 拆分领域规则、应用接口、调度及持久化，建立唯一权威实例、进程监督和可观测健康状态。协议需要稳定身份、权限、动作幂等、版本校验、断线续接及结构化错误。loopback 原型可继续用作测试入口。
2. **持久化和认知边界。** 引入 schema 版本、迁移、状态/事件一致性校验、备份恢复演练和保留策略。真实适配器需要受控事件投递、观察反馈、来源及生命周期标记、故障和预算闸门。真实存档与生产参数需要独立授权。
3. **地图、场景与体验。** 先冻结逻辑坐标和单一地图源，建立类型/内容校验、门和出生点、实例变更持久化。验证多格遮挡、动画与交互状态、移动设备和失败回退，再扩展正式内容。
4. **发布和阶段门。** 扩展端到端故障矩阵、真实设备及 24 小时稳定性验证；补依赖安全检查、许可证通知、构建与回退记录。框架选型、正式 CI 门禁和生产发布由负责人评审决定。

## 修复验收（TASK-01 至 TASK-05，2026-12-04）

原始审查记录已先提交为 `6a7d060`。以上问题描述及工具输出对应审查基线，以下记录对应预研分支的后续修复。

| 审查项 | 修复与证据 | 修改位置 |
| --- | --- | --- |
| R01 / TASK-01 · 已修复 | SQLite BUSY、LOCKED、IOERR 及其扩展码走 0.25–10 秒指数退避。其他异常标为降级，等待人工修复，30 秒探测恢复。故障记录用于日志和健康接口，异常时 HTTP 503，恢复后 200 并保留最近错误摘要。后台 SQLite 工作在线程中执行，关闭时等待在途事务。事件、tick 和 revision 在同一写事务提交；故障恢复依据已提交的游标推进。测试注入一次 IOERR_WRITE、持续 BUSY 和持续 CORRUPT，验证回滚、事件 ID 连续且唯一、健康状态和恢复。 | `server/main.py:88–166`，`tests/test_scheduler.py:33–105` |
| R03 / TASK-02 · 已修复 | 每次服务生命周期创建新 generation，历史数据库可直接读入。同 generation 只接受非递减 revision，重复快照无须重绘。只有完整、校验通过的 GET 快照可切换 generation，拒绝历史 generation 与过期响应。轮询单飞；移动开始后忽略此前发出的查询响应。同步完成前保留提示并暂停发送移动。服务器拒绝旧 generation 移动。Chromium 测试实际停止进程并从早期 SQLite 备份启动，验证低 revision 同步，故障解除后恢复移动。 | `server/main.py:140–186`，`client/main.ts:49–153`，`client/index.html:24`，`tests/test_world.py:83`，`tests/browser.mjs:178` |
| R02、R08 / TASK-03 · 已修复 | 保持 Vite 7、esbuild 0.x 和 pytest 9，仅升级补丁或兼容的小版本。Vite 7.3.8 的 esbuild 依赖允许 0.28 系列，锁文件通过 npm override 固定 0.28.1。pytest 输入清单和锁均更新为 9.0.3。冻结安装、类型检查、构建和浏览器均通过。 | `client/package.json:18`、`client/package-lock.json`、`server/requirements.in:3`、`server/requirements.lock:14` |
| TASK-04、TASK-05 | 原 4 个 Python 用例及 Chromium 主流程保留；新增 4 个 Python 用例并扩展浏览器流程。使用说明补充健康接口和重连语义。 | `tests/test_world.py`、`tests/test_scheduler.py`、`tests/browser.mjs`、原型 `README.md`、本报告 |

### 依赖安全前后对照

审计覆盖 npm 锁内直接和传递依赖（含开发依赖），以及 Python 锁中的全部 18 项。完整告警以 Registry 与 PyPI 公告为准；表内范围是针对原锁版本命中的公告范围。

| 原版本 | 公告、受影响范围 | 修复后 |
| --- | --- | --- |
| Vite 7.3.1 | [GHSA-4w7w-66w2-5vf9](https://github.com/advisories/GHSA-4w7w-66w2-5vf9)、[GHSA-p9ff-h696-f583](https://github.com/advisories/GHSA-p9ff-h696-f583) 影响 7.0.0–7.3.1；[GHSA-v2wj-q39q-566r](https://github.com/advisories/GHSA-v2wj-q39q-566r) 影响 7.1.0–7.3.1。 | Vite 7.3.8 |
| Vite 7.3.1 | [GHSA-v6wh-96g9-6wx3](https://github.com/advisories/GHSA-v6wh-96g9-6wx3)、[GHSA-fx2h-pf6j-xcff](https://github.com/advisories/GHSA-fx2h-pf6j-xcff) 影响 7.0.0–7.3.4（本分支）。[GHSA-698v-4r3x-3vcv](https://github.com/advisories/GHSA-698v-4r3x-3vcv)、[GHSA-r825-w8mm-5pxw](https://github.com/advisories/GHSA-r825-w8mm-5pxw)、[GHSA-587h-7wmj-h5pm](https://github.com/advisories/GHSA-587h-7wmj-h5pm)、[GHSA-9jrq-w75r-8gcw](https://github.com/advisories/GHSA-9jrq-w75r-8gcw)、[GHSA-rq7h-c2jc-7f22](https://github.com/advisories/GHSA-rq7h-c2jc-7f22) 影响 7.0.0–7.3.6（本分支）。 | Vite 7.3.8 |
| esbuild 0.27.7 | [GHSA-g7r4-m6w7-qqqr](https://github.com/advisories/GHSA-g7r4-m6w7-qqqr)，>=0.27.3、<0.28.1。 | esbuild 0.28.1 |
| pytest 9.0.2 | [GHSA-6w46-j5rx-g56g](https://github.com/advisories/GHSA-6w46-j5rx-g56g) / CVE-2025-71176，受影响至 9.0.2，Python 审计重复返回同一 PYSEC ID。 | pytest 9.0.3 |

修复前 npm audit 退出 1（两个受影响包，高 1、低 1），pip-audit 退出 1（pytest 一个独立告警）。修复后两项审计退出 0，当前公告库均未返回已知漏洞，`pip check` 退出 0。依赖未因规避告警而删除。Esbuild 安装脚本提示和 Vite chunk 体积提示仍会显示。

### 回归命令及结果

命令在 `prototypes/phaser-spike/` 执行。环境与原审查相同，系统 Chromium 156.0.8078.79。

| 命令 | 修复前 | 修复后 |
| --- | --- | --- |
| `PIP_CACHE_DIR="$PWD/.work/pip" .venv/bin/python -m pip install -r server/requirements.lock`、`npm --prefix client --cache "$PWD/.work/npm" ci` | 历史 CI 通过 | 0，冻结依赖均可安装 |
| `.venv/bin/python -m pytest -q tests --basetemp=.work/pytest` | 0，4 passed；调度故障探针可复现缺陷 | 0，8 passed，含恢复、退避、健康、去重与过期 generation |
| `npm --prefix client exec -- tsc --noEmit -p client/tsconfig.json`、`npm --prefix client run build` | 0 | 0，构建后仍有大 chunk 提示 |
| `SPIKE_CHROMIUM="$(command -v chromium)" npm --prefix client test` | 0，原有主流程；过期状态探针可复现缺陷 | 0，保留主流程并覆盖同代重连、过期和重复响应、无效快照重试、低修订备份恢复及后续动作 |
| `npm --prefix client --cache "$PWD/.work/npm" audit` | 1 | 0，零命中 |
| `.work/review-audit-venv/bin/pip-audit --disable-pip --no-deps --cache-dir .work/review-pip-audit-cache -r server/requirements.lock` | 1 | 0，零命中 |

### 剩余风险（含合并前修复后的状态）

合并前修复已覆盖原型读取锁竞争（R04），并修复移动请求重放（R05）、内置地图校验（R06）和浏览器故障漏报（R10）。仍待处理的是正式协议中其他动作的幂等与来源绑定（R05）、正式地图导入契约（R06）、跨平台遮挡测试（R07）、锁文件与 CI 可复现性（R09）、端口隔离（R10）及素材再分发授权（R11）。健康状态为进程内数据，重启不会保留历史诊断；退避恢复测试使用故障注入，未验证真实磁盘损坏、跨宿主故障和强杀。generation 用于单一权威进程内的快照代际同步，多实例部署需要另行设计。依赖审计结果反映当前公告库，目标设备、24 小时稳定性和真实认知适配仍未验证。

### GitHub Actions

修复提交 `b17b5d1c26c1cbded2d512940db71d98b4219f06` 的 `verify` 作业成功。锁定依赖安装、pytest、TypeScript/Vite 构建和浏览器集成全部通过。后续仅追加本段 CI 证据，未改变受测实现。[GitHub Actions 运行](https://github.com/EugeneGao-nju/Autolife--game_version/actions/runs/47360518435)

## 合并前独立修复分支

基线 `d60939b89ea781d38fcb20cb72ffdaad290adfb1`（PR #1），远端 `main` 的 `cfcb05f` 已包含在基线历史内。修复分支为 `fix/p0-02-acceptance`。本轮验收覆盖下表四项。

| 问题 | 验收基线 | 修复后证据与位置 |
| --- | --- | --- |
| R10 浏览器故障漏报 | 注入页面异常，测试只打印日志且退出 0。 | `tests/browser.mjs` 为每个页面监控异常、崩溃、提前关闭、浏览器断开、关键请求传输和 HTTP 失败。预期断线与预期移动 409 只在相应用例内允许。负向测试分别注入 pageerror、未处理 Promise 拒绝、Chromium 页面崩溃和关键 GET 中断；`tests/browser-negative.mjs` 对每种情形断言运行器退出 1 及相应诊断。CI 执行该验证。 |
| R05 移动重放 | 相邻位置改变后，旧请求能够再次移动角色。 | `server/main.py` 在同一 SQLite 写事务内校验 generation、查询请求记录、检查 revision 并提交状态与结果。`client/main.ts` 发送 UUID 和预期修订号。原样重试返回同一结果，换载荷复用 ID 被拒，拒绝结果也被保存。并发同键只移动一次，两个同 revision 不同键只有一个成功。旧 generation 重启后返回 409，历史回执仍保存在数据库。模拟回执写入失败后世界状态回滚。 |
| R06 地图数据 | 越界出生点可被持久化；尺寸不符的 Tiled 数据可触发运行时异常。 | `server/maps.py` 在服务初始化前检查场景结构、正整数尺寸、实体坐标、重复及阻挡墙格、出口和目标、Tiled 地板/墙体数据与 tileset。越界点、非法目标、非法尺寸、缺场景和 Tiled 截断等用例得到明确校验错误，启动失败测试确认没有创建数据库。 |
| R04 存储读锁 | 普通世界读取等待约 5 秒后返回无解释的 500。 | `server/main.py` 的读路径不取得 SQLite 写保留锁。真实锁测试验证 `BEGIN IMMEDIATE` 仍可读取、独占锁释放后重试成功；持续独占锁返回 503 + `Retry-After`，损坏文件返回结构化 500 并记录日志。 |

本次依赖与框架版本保持不变。PR #2 的 GitHub Actions 已通过锁定依赖安装、pytest、TypeScript 类型检查、Vite 构建、Chromium 主流程及浏览器负向故障测试。显式执行的 npm audit 和 pip-audit 为本地验证，均未报告已知漏洞；工作流没有单独的依赖审计步骤。[PR #2 CI](https://github.com/EugeneGao-nju/Autolife--game_version/actions/runs/47365364243)

请求回执未配置清理策略；若认知 tick 抢先提交，移动可能因修订号变化而收到 409，客户端同步后由用户发起新动作。单进程、固定 E2E 端口、真实磁盘故障、多实例、素材再分发许可及更广泛 Tiled 格式仍未验收。浏览器测试仍通过测试路由模拟断线；真正多设备和长时运行另行验证。完整命令见 [P0-02 技术验证报告](P0-02-PHASER-SPIKE-REPORT.md)。
