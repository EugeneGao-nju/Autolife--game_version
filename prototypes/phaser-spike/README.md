# P0-02 Phaser 技术预研

首期 19 张地图的独立试玩入口参见[首期世界试玩启动说明](client/scene-preview/README.md)。

从仓库根执行 `cd prototypes/phaser-spike`。使用 Node.js 24、Python 3.12 和 Bash。下列命令从原型根运行。

## 安装和启动

```bash
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.work/pip" .venv/bin/python -m pip install -r server/requirements.lock
npm --prefix client --cache "$PWD/.work/npm" ci
```

第一个终端启动模拟世界：

```bash
.venv/bin/python -m uvicorn server.main:app --host 127.0.0.1 --port 8009
```

第二个终端启动客户端：

```bash
npm --prefix client run dev -- --port 5173 --strictPort
```

本地打开 `http://127.0.0.1:5173`。点击或轻触相邻格子移动，从书房出生点向 (3, 2) 进入走廊，在走廊向 (1, 2) 返回。棕色方块阻挡移动，绿色格子为出口。在书房切换 “Study map” 看同一地图的两条加载路径。初始等待约 5、10、15 秒可依次看到合成书目更新、阅读和睡眠。关闭客户端后后端仍按间隔执行。按 Ctrl-C 停止 API 后再用同一命令启动，可恢复相同数据库中的场景、坐标、书目及进度。

`SPIKE_TICK_SECONDS` 默认 5，设为 0 可暂停模拟。原型数据库默认位于 `.work/world.sqlite3`，可用 `SPIKE_DB` 指定另一个原型数据库。API 只应绑定回环地址。可用 `curl -fsS http://127.0.0.1:8009/api/v1/world` 查询状态，使用 OpenAPI `/docs` 查看移动和合成事件接口。API 端口变动时为 Vite 设置 `SPIKE_API_TARGET`。

## 测试

```bash
.venv/bin/python -m pytest -q tests --basetemp=.work/pytest
npm --prefix client run build
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.work/browsers"
(cd client && npx playwright install chromium)
npm --prefix client test
```

已有 Chromium 时可用 `SPIKE_CHROMIUM="$(command -v chromium)" npm --prefix client test`，跳过下载。浏览器测试在 18009 和 14173 启动独立进程，测试数据库在 `.work/browser-*/`。依赖、缓存、数据库及 `client/dist/` 由 Git 忽略。Playwright 和浏览器可能另外使用宿主临时目录。

## 地图和素材

`assets/world.json` 是服务端的通行、出口和出生点配置。`assets/study.tiled.json` 为原型手工生成的 Tiled 兼容 JSON，包含等距地板、墙层和内嵌 tileset 定义。Phaser 解析 Tiled 层和 tileset，并用同一套自定义投影绘制。`assets/diamond.png` 为本任务程序生成的无第三方素材占位瓦片，随原型提交。Tiled 只覆盖书房的地板和墙层，出口、出生点仍读取直接 JSON。地图一致性测试检查两种格式的尺寸和墙格。

预研数据和事件全部合成，原型不需要密钥或外部认知服务。

## 调度健康与重连

`GET /api/v1/health` 返回调度状态、最近成功 tick、连续失败数和最近一次错误摘要。临时 SQLite 锁或 I/O 错误以 0.25 秒起步指数退避，间隔上限 10 秒。其他错误进入降级状态，每 30 秒探测是否恢复。连续失败期间健康接口返回 HTTP 503；成功后返回 200，保留最近一次故障记录。原型仍以单 Uvicorn 进程运行。

每次启动生成新的 API `generation`，存档的 revision 和事件游标仍保留在 SQLite。浏览器只通过完整的世界查询接受新一代世界；移动请求需携带当前 generation。断线或状态未同步时，客户端暂停发送移动并继续查询。

### V2 · 0 的远程建造工具（隔离实验）

在本目录用 Node 24 执行 `V2_ZERO=1 node server/play-v2.mjs`。本机浏览器访问
`http://127.0.0.1:3000/` 旁观。实验库为 `.work/world-v2/zero-v2.sqlite`。
省略 V2_ZERO 即回到普通模式。仅将子进程标准输入交给受信任的认知宿主。
每行一个 JSON 请求，标准输出每行一个回执。以下是合成测试示例，按需逐行发送。

```json
{"mode":"observe"}
{"mode":"wait"}
{"mode":"preview","action":{"op":"edit","rev":0,"kind":"小树","cells":[[10,10]],"r":0}}
{"mode":"commit","action":{"op":"edit","rev":0,"kind":"小树","cells":[[10,10]],"r":0}}
{"mode":"commit","action":{"op":"undo","rev":1}}
```

宿主按原有节奏提供可选工具，使用 observe 返回的 rev。objects 各项为部件、坐标、朝向。
capacity 依次为场景用量、场景上限、世界用量、世界上限。预览使用当前规则模拟，
提交会重新检查。只有 saved 为 true 才能报告执行成功。失败或回执丢失先重新观察。
不传入人格、记忆或理由，不把示例当成固定目标。宿主未接入时不会自行建造。

V2_ZERO 实验库启动时开放 T5 自由建造。聚落内不设单笔格数、物件数、室内实例数、
材料或容量配额。capacity 的两个上限在 JSON 中为 null。实际可用空间仍受地图、
已有物件、出口通路和主机资源约束。普通模式保留原规则。

### Python 宿主单次验证

在本目录，Python 3.12、Node 24，无新增第三方依赖。先做离线回归。

```sh
python3 -m unittest discover -s tests -p test_zero_once.py
node --test tests/world-v2.test.mjs tests/zero-v2*.test.mjs
```

本机另备仓库外、经审查的私有 Python 模块。导入时不启动调度、不访问模型。
定义同步函数 `decide(observation)`，由原宿主核验身份、状态版本并读取脱敏副本，
将 observation 作为工具上下文，用原模型最多决策一次，关闭自动重试和写回。
仅返回字典 `{"op":"wait"}` 或包含 op=edit、kind、cells、r 的字典。
移动附加 from。部件取自 parts，坐标从 0 起，r 为 0–3。不要返回记忆或理由。
不要将 7×7 的默认点直接映射成预定部件。模块自行负责调用上限、超时和保密。

```sh
python3 -m server.zero_once ../../../private_host.py
```

将示例路径替换为实际仓库外路径。命令会执行该模块，仅使用已审查的本机代码。
每次新建独立编号库，自动观察、调用一次 decide、校验预览、成功才提交、读回并重启核对。
输出 run_id 对应 .work/world-v2/zero-test-<run_id>.sqlite。
等待和拒绝也会复验未写入。只有 committed 且 changed、restart_verified 均为 true
才表示世界改动通过复验，模型来源须另由宿主核实。
