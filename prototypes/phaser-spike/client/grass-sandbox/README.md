# Autolife 草地沙盒

独立的合成试玩页。新存档从 `(0, 0, 0)` 开始，128×128 格全为空草地，地图上没有预设树、地标、道路或河流。地块是 64×32 像素的等距菱形，单步只允许四向移动。

## 启动

从仓库根目录执行。依赖沿用原型锁文件。

```sh
cd prototypes/phaser-spike
python3 -m venv .venv
.venv/bin/pip --cache-dir .work/pip install -r server/requirements.lock
npm --prefix client ci --cache "$PWD/.work/npm" --no-audit --no-fund
client/node_modules/.bin/vite build --config client/grass-sandbox/vite.config.ts
.venv/bin/python -B -m uvicorn server.grass_sandbox:app --host 127.0.0.1 --port 4183
```

在运行服务的机器上打开 <http://127.0.0.1:4183/>。方向键或 WASD 可单击移动或按住连续移动。按 **1**、**2**、**3** 或点工具按钮，再点击地格放置小树、大树或移除已有树。大树树冠会遮绘其后方，碰撞只检查树干所在格。右上角显示坐标与树数，底部显示实际保留和绘制的分块数。

服务器只用沙盒专用 `.work/grass-sandbox/save/grass-sandbox.sqlite3`，并检查独立 SQLite 应用标识和格式版本。刷新或重启使用同一文件恢复树和玩家坐标。若需另建空白试验，可给启动命令设定 `AUTOLIFE_GRASS_SAVE_DIR`，指向 `.work/grass-sandbox/` 下另一个目录。

## 验证

在原型目录执行以下命令。浏览器脚本自行管理服务与专用临时合成存档，运行前保持 4183 空闲，或用 `GRASS_TEST_PORT` 指定另一端口。需要以 `CHROMIUM` 指定浏览器路径时，默认是 `/usr/bin/chromium`。

```sh
client/node_modules/.bin/tsc -p client/grass-sandbox/tsconfig.json
node tests/grass-sandbox/browser.mjs
node --test tests/scene-preview/model.test.ts
.venv/bin/python -B -m pytest -q -p no:cacheprovider tests/scene-preview --basetemp=.work/grass-regression
```

沙盒浏览器检查从空草地开始，用键鼠完成放树、移除、碰撞、刷新与重启，并从 `(0, 0, 0)` 走至 `(127, 127, 0)`。截图写入 `.work/grass-sandbox/browser-*/`。每个分块有 16×16 格，离开可见范围的草地块从客户端缓存移除。在云端 Chromium 的单次 254 步记录中保留峰值为 6 / 64 块，用时 18.23 秒，包含界面连续走的 55 毫秒步间隔、绘制和服务端 SQLite 提交。这个结果衡量该路线的端到端行走，未测帧率或极端树密度。
