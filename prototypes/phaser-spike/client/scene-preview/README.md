# Autolife · S001 起居书房和 S002 走廊

这是叠加在 PR #20 上的合成试玩切片。安装、运行和故障测试均使用本仓库的原型目录。P1–P6 正式阶段门 **NOT RUN**。[P0 结项记录](../../../../docs/releases/P0_CLOSEOUT.md) · [冻结场景设计](../../../../docs/releases/SCENE_SYSTEM_V1.0.0_FREEZE.md) · [持久化设计](../../../../docs/design/PERSISTENCE_SYSTEM.md)

## 启动试玩

从仓库根执行。使用 Linux、Node 24、Python 3.12 和仓库锁。

```sh
cd prototypes/phaser-spike
python3 -m venv .venv
.venv/bin/pip --cache-dir .work/pip install -r server/requirements.lock
npm --prefix client ci --cache "$PWD/.work/npm" --no-audit --no-fund
client/node_modules/.bin/vite build --config client/scene-preview/vite.config.ts
AUTOLIFE_PLAY_DB="$PWD/.work/scene-preview/play.sqlite3" .venv/bin/python -B -m uvicorn server.scene_preview:app --host 127.0.0.1 --port 4173
```

在运行服务的机器上打开 `http://127.0.0.1:4173/`。Cloud 的回环地址仅在该云环境内可访问。页面和确认位置请求由同一个 FastAPI 进程提供。

首次启动在 S001 的 `(6,8,0)`。按两次 **↓**，经过书房门槛 `(6,9,0)` 到 S002 的 `(2,1,0)`。按两次 **↑**，经过走廊门槛 `(2,0,0)` 回到 S001 的 `(6,8,0)`。也可用 WASD；单击地面检视坐标。每步等服务端确认，走廊远端是封墙。关闭后重开页面，或停止并以同一数据库路径重启后端，会恢复已提交的场景、格坐标与朝向。

## 地图、门与存档

[scenes.json](../../assets/scene-preview/scenes.json) 保留 #20 的 12×10 书房、5×14 走廊、家具占地、配色、两扇门及到达格。后端从同一夹具解析家具阻挡与两条有向门边。站在门槛上且向门外迈步才触发切换，落点与目标门槛分离。前墙显示方式只影响绘制。

单进程使用合成试玩库专属文件锁和短 SQLite 写事务。命令带上已确认的世代及版本，旧命令和同时提交的重复版本被拒绝。数据库提交后，前端才采用新场景和坐标。响应丢失或写入异常会重新查询确认位置。当前采用单文件回滚日志及 FULL 同步，存档格式用 SQLite application ID 和版本标识区分。检测到非法或旧格式时会显示只读书房起点，保留原文件。请使用另一条不存在的**合成试玩库**路径开启新存档。此入口用于隔离试玩，勿指向真实存档或私人认知数据。

## 重复验证

在原型根目录执行。浏览器脚本会启动构建产物，在临时数据库上测试两次过门、墙和家具、失败事务、页面关闭重开、后端重启、每个可达格、遮挡和拾取。截图位于 `.work/scene-preview/`。

```sh
node --test tests/scene-preview/model.test.ts
client/node_modules/.bin/tsc -p client/scene-preview/tsconfig.json
.venv/bin/python -B -m pytest -q -p no:cacheprovider tests --basetemp=.work/pytest-portal
CHROMIUM=/usr/bin/chromium node tests/scene-preview/browser.mjs
```

服务只暴露本试玩页面所需的位置读取和单步提交。正式行动调度、在途预留、场景及动作通用接口、人物 0、认知、联合快照和真实数据迁移留正式阶段。
