# TIME P0 设计审查与参考验证报告

版本 v0.1.0-proposed，审查方式为本轮设计自审。正式工程 NOT RUN。

## 基线与范围

选定 Codex Cloud 实例已连接，状态显示其来自已发布且当前的配置。检出唯一匹配远端 EugeneGao-nju/Autolife--game_version；环境 API 未提供显示名称，按选定实例、已发布配置及仓库交叉核查。起始工作区 clean，远端 main 和冻结基线均为 `9d32e570955683b0b987d99d79813e05c1e1ea82`。开始时未见本地或远端同名分支及既有同名 PR。并行 PR #9–#16 是未冻结候选。改动仅新增 TIME 文档、ADR 候选及离线探针。未调用真实 API 或使用真实记录。

## 审查结论

- 时钟转换保留有理余量。UTC 校时与不连续运行区间无权推进世界。欠账阈值按采样后检测，因此可超过阈值至多一个已接受采样额度；该上界和对正常负载的影响需宿主实测。虚拟模型计数以一秒一个合成唤醒，生产节奏继承桥接配置。
- D13 支配事件前态，X1 水位逐项原子推进；同刻前序已落盘而 tick 未封口时，普通快照以可重试响应隔离。管理诊断与角色投影分权。正式查询的计时差分、回执授权与缓存需在 G-S04A 实测。
- 不可延迟的未来失效需准入前排除或有合法替代证明。探针只验证最小服务区间和回退见证，联合容量、全员匹配、真实权限及公平性仍由冻结门验证。
- 联合恢复需协调人格文件、SQLite 与真实账本。TIME 探针用独立账本证明合成费用独立于时间线上下文，未模拟完整联合存储。环境校正探针验证最小装饰白名单、幂等与隔离，完整属性分类和恢复调度入口仍待审查。
- 回退方式为撤回候选配置或关闭对应功能。正式存储迁移、宿主选择、角色数据迁移、授权根、暂停与在途模型检查点以及收件人可见性等待责任方签收。[接口登记](../design/TIME_INTERFACES.md)

## 运行证据

运行目录为仓库根，pytest 从原型根执行。Python 3.12.14、SQLite 3.53.1、pytest 9.0.3、TypeScript 5.8.3、Node 24.22.3。Python 与 JS 回归依赖按既有锁安装；TIME 探针使用标准库。SQLite 临时库使用系统临时目录，Python 虚拟环境和 npm 重试缓存位于原型目录。

|命令或检查|实际结果|
|---|---|
| `python3 prototypes/phaser-spike/tests/time_review/probe.py` | 退出 0；11 个 unittest 方法通过，含 11 个 X1 故障子例和 3 个到达时序子例，方法数与断言数分别计。背压初次加入后，正常比例夹具因未模拟封口产生积压，修正夹具后重跑通过。 |
| `python3 prototypes/phaser-spike/tests/scene_review/rc4_probe.py`、`rc4_independent_probe.py` | 各退出 0；分别 43 组、8 项。 |
| 同目录 `rc2_probe.py`、`rc3_independent_probe.py` | 各退出 0；独立 rc.3 报告 25 项见证。 |
| 同目录 `rc3_probe.py` | 直接对现行冻结树退出 1，旧探针预期 Schema v3。按原独立报告在分离 worktree `c8ee03e` 运行退出 0，61 组。临时 worktree 已移除。 |
| `python3 prototypes/phaser-spike/tests/map_review/legacy_probe.py`、`verify_docs.py` | 各退出 0；legacy 27 组，文档编号及上位矩阵核对通过。 |
| `tsc prototypes/phaser-spike/tests/map_review/coordinates.ts --strict --target es2022 --module commonjs --outDir prototypes/phaser-spike/.work/time-map`，再用 Node 对 `vectors.json` 输出 JSON，随后 `python3 prototypes/phaser-spike/tests/map_review/rc3_probe.py prototypes/phaser-spike/.work/time-map/results.json` | 各退出 0；28 轴向和 4 镜头向量，地图 rc.3 共 34 组。首次 npm CI 因默认缓存不可写失败，改用原型内缓存后安装成功。 |
| `.venv/bin/python -m pytest -q tests --basetemp=.work/time-pytest` | 退出 0；25 passed。 |
| `git diff --cached --check`、冻结基线文件差异复核 | 退出 0；补丁仅新增 9 个 TIME 文件，冻结文件零差异。 |

实际宿主、真实连续性检测、长时间及压力测试、浏览器、正式权限、真实多库联合恢复与生产验收均未运行。P0 离线证据供负责人评审。
