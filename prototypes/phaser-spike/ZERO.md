# Agent 0 接入最新版 V2

仓库里现在有两条接入路径，共用同一个引擎和同一份私有存档约定。

| 模式 | 世界归属 | 入口 | 0 能做什么 |
|---|---|---|---|
| **自主实验模式** | 0 自己的世界，玩家不参与 | `server/zero_continuous.py` + `server/zero-host.mjs` | 建造、拆除、移动、等待；宿主签发创造授权 |
| **共享世界模式** | 与玩家同一个服务端世界 | `server/zero_bridge.py` + `server/play-v2.mjs` | 只有建造、拆除、移动、等待；遵守玩家同样的规则 |

两条路径的决策都来自同一个既有调用链：`<宿主目录>/qoder_only.py`，人格与记忆来自 `<宿主目录>/zero_context.txt`，都在仓库外，不进 Git。

## 引擎改动

`server/world-v2.mjs` 增加一个**默认关闭**的创造授权分支，只有当宿主在存档里写入 `grant.creative === true` 时才生效。它取消的是材料消耗、等级门槛、容量上限和单笔 16 格上限；墙、入口、封闭格、农牧通道、水面与山岩、室内外限制、建筑仅限聚落、可达性校验和安全上限全部保留。不开这个开关时，引擎行为与上游完全一致。

## 自主实验模式

宿主 `server/zero-host.mjs` 是世界的唯一写入者，只接受 stdin 行协议：

```
{"mode":"observe"}                     取增量观察
{"mode":"digest"}                      取全量世界摘要
{"mode":"baseline","summary":{...}}    设定基线，用于算相对变化
{"mode":"actions","since":N}           取动作流水，用于崩溃恢复
{"mode":"snapshot","name":"..."}       用 serialize() 产出可恢复快照
{"mode":"preview","action":{...}}      引擎校验，不写入
{"mode":"commit","action":{...}}       引擎校验并写入
{"mode":"wait"}                        不操作
```

HTTP 侧只读：`GET /state` 供客户端和观察端刷新，`POST /capture.png` 接收截图。世界指令不能从 HTTP 进来。

运行器 `server/zero_continuous.py` 负责循环、预算和停止条件：

```powershell
# 在本工作区的 prototypes/phaser-spike 目录下
py -3 server/zero_continuous.py <实验名> fresh --sample initial
py -3 server/zero_continuous.py <实验名> import-experiences --from <上一个实验目录>
py -3 server/zero_continuous.py <实验名> run --qoder --host <宿主目录>/qoder_only.py `
  --max-seconds 86400 --max-calls 500 --max-credits 1000
py -3 server/zero_continuous.py <实验名> status
py -3 server/zero_continuous.py <实验名> pause
py -3 server/zero_continuous.py <实验名> resume
py -3 server/zero_continuous.py <实验名> restore --snapshot round-000020
```

停止条件：跑满轮数、时间上限、Credits 上限、连续 30 轮等待、连续 5 次失败、宿主报告额度低于 20%、存档异常。

产物都在 `.work/world-v2/zero-continuity/<实验名>/`：`world.sqlite`、`baseline.sqlite`、`cognition.json`、`events.jsonl`、`state.json`、`snapshots/`（每 10 轮）、`captures/`（每 25 轮）、`reports/`（每 50 轮）。

截图需要无头浏览器。默认探测 Chrome 和 Edge，可用 `ZERO_BROWSER` 指定可执行文件路径；找不到时截图失败会被记录，不影响实验继续。

## 共享世界模式

游戏服务 `server/play-v2.mjs` 仍是唯一写入者，桥接器只走 HTTP：

- 读：`GET /state`（游戏自己的快照）、`GET /history?since=<rev>`（区分 `client` 与 `zero-bridge` 来源）
- 写：`POST /preview` → `POST /act`，带 `X-Zero-Channel: 1`

服务侧新增两处：`V2_DB` 指定存档（文件必须已存在，绝不静默新建，且与 `V2_SETTLEMENT` / `V2_TERRAIN` / `V2_TEST` 互斥），以及 `/history` 只读端点。

```powershell
# 终端 A
node server/play-v2.mjs
# 终端 B
py -3 server/zero_bridge.py --experiment <实验名> --prime
py -3 server/zero_bridge.py --experiment <实验名> --dry-run
py -3 server/zero_bridge.py --experiment <实验名> --host <宿主目录>/qoder_only.py --authorize-model
```

`--prime` 只记录观察基线，`--dry-run` 只打印 0 将看到的观察，两者都不调用模型、不改动世界。

## 私有存档

世界、经历、计划、快照和截图不进这个公开仓库。它们进私有状态仓库：

```powershell
py -3 <私有仓库>/scripts/run_with_sync.py --repo <私有仓库> `
  --agent-root <Agent 0 项目目录> --game-root <游戏仓库> --experiment-id <实验名> -- <实验命令>
```

运行前拉取并校验最新快照，运行后创建快照、提交、推送。备份用 SQLite 备份 API 处理活动数据库，带清单、SHA256、密钥扫描，恢复用 `scripts/state_restore.py`。

## 本地验证

```powershell
node --test tests/world-v2.test.mjs tests/settlement.test.mjs
py -3 -m unittest tests.test_zero_continuous
py -3 -m unittest tests.test_zero_bridge
```

全部不调用模型。
