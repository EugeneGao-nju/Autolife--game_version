# Autolife · 首期世界试玩

这是包含书房物件交互的合成试玩切片，继承 PR #20 的地图预览和 PR #21 的位置存档。安装、运行和故障测试均使用本仓库的原型目录。P1–P6 正式阶段门 **NOT RUN**。[P0 结项记录](../../../../docs/releases/P0_CLOSEOUT.md) · [冻结场景设计](../../../../docs/releases/SCENE_SYSTEM_V1.0.0_FREEZE.md) · [持久化设计](../../../../docs/design/PERSISTENCE_SYSTEM.md)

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

首次启动在 S001 的 `(6,8,0)`。按两次 **↓**，经过书房门槛 `(6,9,0)` 到 S002 的 `(2,1,0)`。按两次 **↑**，经过走廊门槛 `(2,0,0)` 回到 S001 的 `(6,8,0)`。也可用 WASD；单击地面检视坐标。每步等服务端确认。画面下方列出当前场景各出口的目标、门槛坐标和方向键。走廊的 `(3,13,0)` 向 **↓** 通门厅，`(4,11,0)` 向 **→** 通储藏及工作区域，`(2,13,0)` 保留为封闭的庄园扩建方向。关闭后重开页面，或停止并以同一数据库路径重启后端，会恢复已提交的场景、格坐标与朝向。

## 书房物件

从书房初始位置按七次 **↑** 到 `(6,1,0)`，按 **E** 或点击相邻的书架可查看原创短文。按 **Esc** 或点击「关闭」回到场景。查看期间方向键和 WASD 不会移动角色。

从 `(6,1,0)` 按三次 **↓**、两次 **←** 到 `(4,4,0)`，按 **E** 或点击台灯灯罩可切换明暗。物件需要四向相邻，点击按当前画面遮挡处理。走廊没有物件交互。

台灯是临时灯效，在同一页面往返走廊时保留，重新打开页面恢复点亮。书架查看和台灯都不写档。冻结动作契约要求变更先登记并过门，本切片沿用现有位置存档接口。见 [动作命令契约](../../../../docs/design/ACTION_COMMAND_CONTRACT.md)。

## 地图、门与存档

[scenes.json](../../assets/scene-preview/scenes.json) 提供 12×10 书房和 5×14 走廊的原有布局与交互。分组地图位于 [initial-world](../../assets/scene-preview/initial-world)，与[首期世界确认稿](../../../../docs/design/INITIAL_WORLD_STRUCTURE.md)的 19 个场景、21 条双向连接及五类封闭预留对应。等距地块为 64×32，四向单步，所有坐标位于 Z=0。

服务端验证地图、登记可用的双向门，但 `/play/maps` 只返回当前已确认场景；可见出口仅含本侧门槛及离开方向，不返回目标场景 ID 或落点。站在门槛且朝门外迈步才触发切换，入场使用对侧门的专用落点与朝内方向。各场景的地图坐标和朝向独立。入口和落点都必须从场景出生格可达。预留标记可步行查看，该处边界拒绝出场。前墙显示方式仅影响绘制。

单进程使用合成试玩库专属文件锁和短 SQLite 写事务。命令带上已确认的世代及版本，旧命令和同时提交的重复版本被拒绝。数据库提交后，前端才采用新场景和坐标。响应丢失或写入异常会重新查询确认位置。原书房和走廊的合成位置存档可直接恢复。当前采用单文件回滚日志及 FULL 同步，存档格式用 SQLite application ID 和版本标识区分。检测到非法或旧格式时会显示只读书房起点，保留原文件。请使用另一条不存在的**合成试玩库**路径开启新存档。此入口用于隔离试玩，勿指向真实存档或私人认知数据。

## 重复验证

在原型根目录执行。API 测试逐向验证 42 条有向门、全部封闭位置、19 个场景可达，以及旧两场景存档。浏览器脚本从玩家入口走到聚落与遗迹内部，重启后端并返程。它也在合成数据库上验证远处拒绝、书架键鼠和焦点、灯效像素变化、切场和重开两类状态，以及门、碰撞、保存失败、后端重启、每个可达格、遮挡和拾取。截图位于 `.work/scene-preview/`。

```sh
node --test tests/scene-preview/model.test.ts
client/node_modules/.bin/tsc -p client/scene-preview/tsconfig.json
.venv/bin/python -B -m pytest -q -p no:cacheprovider tests --basetemp=.work/pytest-portal
CHROMIUM=/usr/bin/chromium node tests/scene-preview/browser.mjs
```

服务暴露本试玩页面所需的地图、位置读取和单步提交。正式行动调度、在途预留、场景及动作通用接口、人物 0、认知、联合快照和真实数据迁移留正式阶段。


## 前端补做草案

启动后点「进入世界」。方向键/WASD 走路，E 或鼠标点可交互物件；「地图点击 → 步行寻路」切换为点格走路，只走当前场景，遇到对象、手动输入或未确认移动时不继续排队。右键拖动镜头，也可跟随、切换 ×2、复位。M 打开菜单，Esc 返回；设置里可切换标准/沉浸 HUD，保存在当前浏览器。断线先读权威位置；失败可重连或返回起始页，不重发移动。

世界地图、探索解锁、档案、事件记录和音频暂缺真实依赖。终端状态由服务端报告；不展示假地点、路线、知识或事件。具备当前场景裁剪不等于有跨场景探索记录、玩家登录或多人权限。正式验证入口是 FastAPI 托管的 Vite 生产构建，不对外开启 Vite 开发服务器。

验收用 Node 24。现有 Chromium 脚本额外覆盖菜单、鼠标寻路、HUD 保存和连接中断；Python 实测全部通行及预留口，并检查每次地图读取只有当前场景、无目标/落点。独立草地沙盒 PR #31 和冻结设计文档不在本次改动内。
