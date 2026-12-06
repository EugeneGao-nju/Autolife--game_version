# P0-02 Phaser 技术验证报告

日期：2026-12-04。分支：`spike/p0-02-phaser`。基线：`cfcb05f`。受测实现：`64f5ef3cbdef66ec987731e1bb52249fcdce88c9`。

## 环境和复现

Codex Cloud Linux x86_64。Node 24.22.3、npm 11.19.1、Phaser 3.90.0、TypeScript 5.8.3、Vite 7.3.1、Playwright 1.58.2、系统 Chromium 156.0.8078.79。Python 3.12.14、FastAPI 0.135.1、Uvicorn 0.41.0、SQLite 3.53.1、pytest 9.0.2。完整依赖版本见 `client/package-lock.json` 和 `server/requirements.lock`。

从仓库根执行以下命令。本次配置使用原型内虚拟环境和缓存，浏览器及构建工具可使用宿主临时目录。

```bash
cd prototypes/phaser-spike
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.work/pip" .venv/bin/python -m pip install -r server/requirements.lock
npm --prefix client --cache "$PWD/.work/npm" ci
.venv/bin/python -m pytest -q tests --basetemp=.work/pytest
npm --prefix client run build
SPIKE_CHROMIUM="$(command -v chromium)" npm --prefix client test
```

锁定依赖安装、后端测试、类型检查及构建、浏览器集成验证退出码均为 0。4 个 pytest 用例通过，用时 0.14 秒。类型检查与构建合计 3.81 秒，Vite 打包 2.74 秒。JS 产物 1,212.48 kB，gzip 334.29 kB。环境内 `node_modules` 约 206 MiB，虚拟环境约 45 MiB，构建目录约 1.2 MiB。

## 实测结果

| 范围 | 输入与实际结果 |
| --- | --- |
| 构建和通信 | 浏览器加载 Vite 生产预览，启动时通过代理读取 FastAPI 状态。点击后端接受的相邻格，坐标随响应更新。 |
| 10×10 等距与两种格式 | 直接 JSON 和 Tiled 兼容 JSON 均显示书房；测试比较地图尺寸、64×32 投影尺寸和两处墙格。选择 Tiled 时 Phaser 解析等距方向、图层和 tileset，渲染像素与 PNG 一致。 |
| 移动、碰撞和遮挡（AT-03） | 相邻墙格和非法移动被拒绝，状态保留。演员处于重叠物体后方时，画布像素为 `[140,99,62,255]`；处于前方时为 `[247,207,101,255]`。两条路径均实测墙格拒绝。 |
| 独立场景（AT-04） | `study (2,2) → hall (2,2) → study (2,2)`。去程点击书房 (3,2)，回程点击走廊 (1,2)。另用 Playwright 触摸事件验证一次回程。 |
| 认知映射（AT-05） | 合成 BROWSE 新建未读书目，APPRAISE 后变为已读并显示 reading，CONSOLIDATE 显示 sleeping。缺少书目的 APPRAISE 被拒绝。 |
| 持久化和去重（AT-07 子集） | 退出并重启 Uvicorn，以同一 SQLite 恢复走廊位置、书目、睡眠及 revision 18。重复 BROWSE 返回 `applied: false`，状态完全一致。4 路并发同键请求只应用 1 次，同键异类返回 409。 |
| 客户端关闭（AT-07 子集） | 触摸回程后关闭 Chromium。同一个 FastAPI 进程从 tick 3 推进到 6，revision 达到 25，书目事件 ID 更新。 |
| 初步 CI | 原型 workflow 使用 GitHub 托管运行器预装的 Chrome 并执行锁定安装、后端测试、构建和浏览器集成。运行结果见 PR 检查。 |

## 失败、警告与未验证项

- 首次 GitHub Actions [运行](https://github.com/EugeneGao-nju/Autolife--game_version/actions/runs/47356902885) 的后端测试和构建通过，Chromium 安装步骤退出 1，浏览器测试未执行。细节日志下载被拒绝。第二次使用 Playwright 官方镜像的[运行](https://github.com/EugeneGao-nju/Autolife--game_version/actions/runs/47357101264)在锁定依赖安装阶段退出 1。最终 workflow 沿用首次通过构建的托管运行器，并直接使用预装 Chrome。
- 最终本地命令无失败。Vite 报告单个 JS chunk 超过 500 kB。npm 11 提示 esbuild postinstall 未登记，当前锁定安装和构建仍通过。
- 未验证真实手机及最低规格设备、浏览器矩阵、帧率/切场延迟分位数、Android 封装、24 小时稳定性、强杀/磁盘故障和正式存档备份恢复。触摸证据来自 Chromium 模拟输入。
- 未运行 Tiled 编辑器往返导出或 Godot 原型。Tiled 输入限定为该手工生成的有限等距地图和单瓦片集；未覆盖多瓦片集、对象层、无限地图、翻转和高度。
- 未验证真实认知适配、生产宿主、正式 API 鉴权或多实例运行。真实 DeepSeek 调用 0 次。数据均为合成。

## 风险与后续验证

直接 JSON 与 Tiled 的重复墙格可能漂移，目前靠测试校验。正式内容流程需指定单一来源并校验出口和出生点。按脚点排序适用于本次单格矩形，复杂家具、多格和透明遮挡仍需样例。500 ms 轮询与单 SQLite 写入适用于原型；仍需衡量移动网络成本和并发压力。单进程调度可在浏览器关闭后执行，宿主退出会停止调度且没有停机补算。当前事件去重只覆盖认知事件；动作幂等、正式协议、鉴权与迁移另行评审。

原型和 CI 位于预研分支。正式代码目录未写入游戏实现。回退可撤销原型及 workflow 提交；没有生产数据迁移。选型仍待负责人批准。参见 [ADR-002 草案](../adr/ADR-002-game-framework.md)。

## 合并前修复分支补充验证

分支 `fix/p0-02-acceptance` 基于 PR #1 的 `d60939b89ea781d38fcb20cb72ffdaad290adfb1`。PR #1 保留原历史。新增 17 个 pytest 用例及 4 个 Chromium 失败注入场景，原有主流程保留。使用 Python 3.12.14、Node 24.22.3、SQLite 3.53.1、Chromium 156.0.8078.79。

从原型根执行以下命令。本地每条命令退出 0，负向验证的四个 E2E 子进程分别退出 1，由外层测试验证退出码和诊断。

```bash
.venv/bin/python -m pytest -q tests --basetemp=.work/acceptance-fix-pytest
.venv/bin/python -m pytest -q tests/test_acceptance.py -k 'concurrent or replayed or restart or receipt or reader' --basetemp=.work/acceptance-fix-concurrency
npm --prefix client exec -- tsc --noEmit -p client/tsconfig.json
npm --prefix client run build
SPIKE_CHROMIUM="$(command -v chromium)" npm --prefix client test
SPIKE_CHROMIUM="$(command -v chromium)" node tests/browser-negative.mjs
npm --prefix client --cache "$PWD/.work/npm" audit
.work/review-audit-venv/bin/pip-audit --disable-pip --no-deps --cache-dir .work/review-pip-audit-cache -r server/requirements.lock
```

- 全部 25 个 pytest 通过。定向并发、重试、重启、回执回滚及 SQLite 读取异常验证中 8 个通过。
- TypeScript 类型检查、Vite 正式构建和 Chromium E2E 均通过。两房间往返、认知事件去重、SQLite 重启恢复、浏览器关闭后继续 tick、低 revision 备份恢复后正常移动仍通过。
- 页面异常、未处理拒绝、页面崩溃和关键 GET 请求失败的四个负向用例均验证了非零退出。npm audit 和 pip-audit 均为零已知漏洞。大 chunk 警告仍存在。
- 详细前后对比和未验证事项见 [工程审查报告](P0-02-CODE-REVIEW.md)。本轮使用合成数据，真实模型调用为 0。

## 结项候选补证

第 19 号草案的 [首期 Web 最低参考环境](P0_WEB_REFERENCE_BENCHMARK.md)记录后续桌面及模拟触摸补测、实际资源约束、逐轮数据和复现命令。本报告上方保留原轮未验证事项。当前 Phaser Web 选型批准状态见[结项批准记录](../releases/P0_CLOSEOUT.md)。
