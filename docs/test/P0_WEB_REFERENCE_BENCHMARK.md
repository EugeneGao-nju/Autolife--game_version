# P0-02 / P0-06 首期 Web 最低参考环境

范围为 TDD §4、§10、§11 的两场景 Web 合成原型。基于 #19 已独立复核的 `8e99d88037858e094d01b1b085dd25b2c113a977`。本次补测只改性能探针与证据。阈值为稳定 **≥30 FPS**，暖切场 **p95 ≤1 秒**。负责人已接受本轮 2 vCPU / 8 GiB Chromium 作为 P0 参考，4 GiB 硬上限仍留后续验收。批准及生效条件见[结项批准记录](../releases/P0_CLOSEOUT.md)。

## 配置与可复现边界

| 项目 | 实测配置 |
|---|---|
| CPU | Linux x86_64，Intel Xeon Platinum 8573C。容器 cgroup v2 的 CPU 配额 `cpu.max = 200000 100000`，有效 cpuset 为 `0-2`；命令用 `taskset -c 0,1`，探针核实实际 affinity 为 `0-1`。子进程继承同一 CPU 亲和配置，共用 2 vCPU 配额。 |
| 内存 | 容器共享硬上限 `memory.max = 8589934592`（8 GiB）。cgroup 挂载只读；尝试用户级 systemd scope 失败，退出 1，原因是用户总线不可用。采用可核对的 2 vCPU / 8 GiB 替代基线并采样整容器内存。4 GiB 硬上限未验证；若须将 4 GiB 纳入批准的硬件最低配置，需要可设置独立 cgroup 的环境复测。 |
| 浏览器 | Debian Chromium 156.0.8078.79，无头、GPU 禁用，Phaser Canvas 2D。桌面 1000×800 CSS px、DPR 1、鼠标。模拟移动视口 640×600 CSS px、DPR 1、移动视口行为及触摸事件，以 Playwright tap 走同一权威 API。 |
| 工具链 | Node 24.22.3、TypeScript 5.8.3、Phaser 3.90.0、Vite 7.3.8、Playwright 1.58.2；Python 3.12.14、FastAPI 0.135.1、Uvicorn 0.41.0、SQLite 3.53.1。沿用锁定依赖，使用 Vite 生产构建的本地预览与回环代理。页面拦截并检查所有异源请求，R10 等正式授权交付不在本性能样本。 |
| 结构与数据 | 起居书房与走廊均为 10×10 逻辑格（地砖 64×32），720×385 Canvas 位图。每场景 100 格地面、1 个通道和 1 个活动角色，书房 2 个墙体，走廊 3 个。采样启用书房 Tiled、走廊直接 JSON；两场景均为占位素材。轮询按原型默认 500 ms 运行，合成世界定时推进关闭，移动写入临时 SQLite。真实 API 调用为 0。 |

## 采样和判定

每种视口使用 3 个新浏览器上下文，每轮先双向预热。分别在两场景驻留 10 秒，每秒按实际画布全尺寸清屏次数计数。Phaser 3.90 的 CanvasRenderer 在每次画布绘制轮开始时清屏，探针只统计游戏画布；该指标衡量游戏绘制频率，屏幕合成呈现由后续真实设备验收。每次只打开一个测量上下文，确认目标场景后采样。暖切场每轮 20 次、每方向 10 次，测量从点击或轻触动作发起到 HTTP 200、目标位置与地图标记就绪且目标画布再绘制一轮，按 nearest-rank 取 p95。每组分别汇总 60 次切换，绘制采样总计 120 秒。

同一轮两场景的每个 1 秒采样窗都须达到 30 次绘制，且该轮切场 p95 不得超过 1000 ms。触摸输入每次核对 HTTP 200 和目标位置，并检查浏览器触点能力。旧快照里的 57.0 FPS / 93.5 ms 是 3 秒 rAF 单次代理样本，与本文实际画布绘制和不同等待终点的测量分开。

## 复现命令和产物

从 `prototypes/phaser-spike` 执行。创建虚拟环境和安装依赖沿用[原型运行说明](../../prototypes/phaser-spike/README.md#安装和启动)。

```sh
node --check tests/closeout-benchmark.mjs
npm --prefix client run build
taskset -c 0,1 env SPIKE_CHROMIUM=/usr/bin/chromium node tests/closeout-benchmark.mjs
```

探针逐轮输出两场景每秒绘制计数、切场延迟、浏览器版本、CPU 配额、CPU 亲和性、内存上限和 cgroup 采样峰值。当前环境的逻辑 CPU 编号适用于上述命令；其他参考环境需选择该 cgroup 允许的两个逻辑 CPU，并记录实测上限。

生产模式原型构建文件总计 1,216,586 B。主 JS 1,214,036 B，`gzip -nc` 为 332,666 B。HTML 1,274 B，Tiled JSON 1,032 B，瓦片 PNG 244 B。锁定的开发依赖占用 `du -sm` 约 206 MiB（Node）和 44 MiB（Python 虚拟环境）；这些依赖体积与浏览器下载体积分别计量。Vite 报告原有大 chunk 警告。

## 本轮实测结果

| 视口 / 轮 | 书房均值 / 最低 1 秒 FPS | 走廊均值 / 最低 1 秒 FPS | 20 次热切场 p95 | 结论 |
|---|---|---|---|---|
| 桌面 1 | 60.0 / 60 | 60.0 / 60 | 69.88 ms | PASS |
| 桌面 2 | 59.9 / 59 | 60.0 / 59 | 83.68 ms | PASS |
| 桌面 3 | 60.0 / 60 | 59.7 / 57 | 83.68 ms | PASS |
| 模拟触摸 1 | 60.0 / 60 | 59.6 / 57 | 102.26 ms | PASS |
| 模拟触摸 2 | 60.0 / 60 | 59.8 / 58 | 116.29 ms | PASS |
| 模拟触摸 3 | 59.7 / 57 | 59.7 / 57 | 116.89 ms | PASS |

- **桌面**汇总 p95 为 83.68 ms（60 次）；去走廊 82.98 ms，回书房 84.02 ms，各 30 次。
- **模拟触摸**汇总 p95 为 116.29 ms（60 次）；去走廊 105.35 ms，回书房 117.46 ms，各 30 次。
- 共享 cgroup 内存采样间隔 200 ms，起始 276.5 MiB，采样峰值 623.9 MiB；含容器其他进程与缓存，非应用独占 RSS。

实测探针退出 **0**。语法检查与锁定依赖下的 Web 构建均退出 **0**。模拟触摸每轮触点数为 1，浏览器 CSS 画布为 608×325.11，所有预热、采样定位和测量切换均经 tap 成功；桌面 CSS 画布为 720×385。两组均通过两个性能阈值。资源范围为同一台云环境、合成两场景和上述硬上限。Android 实机、正式低端设备矩阵、GPU 屏幕呈现及发布验收仍未运行。

同轮原型回归从原型根执行。`.venv/bin/python -B -m pytest -q -p no:cacheprovider tests --basetemp=.work/pytest-minimum-web` 退出 0，251 例 / 203 子例。`SPIKE_CHROMIUM=/usr/bin/chromium npm --prefix client test` 与 `SPIKE_CHROMIUM=/usr/bin/chromium node tests/browser-negative.mjs` 均退出 0，覆盖 JSON/Tiled、遮挡、鼠标与触摸、同源 API、重启恢复及四个预期失败探针。原 workflow 及通过条件保持原样。
