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

严重程度按修复优先级划分。高表示影响可靠运行或需优先更新的依赖风险；中表示在扩展、异常恢复或复现时有明确影响；低表示工程卫生或原型测试韧性。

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
