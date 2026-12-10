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
