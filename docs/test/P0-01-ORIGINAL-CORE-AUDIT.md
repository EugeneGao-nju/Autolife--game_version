# P0-01 原认知核心只读审计证据

2026-12-06。负责人授权接通 Windows 后，Dot 在 Windows 本机对原版 0 的白名单源码做了只读审计和隔离测试，并确认以下结果。Codex 仅记录证据并核对游戏仓库文档。此记录补齐 TDD §15 的 P0-01 源码与测试能力证据，待原独立复核者核对本提交的记录。本证据纳入负责人已批准的 P0-07 决定，生效条件见[结项批准记录](../releases/P0_CLOSEOUT.md)。

## 版本、范围与许可

| 项目 | Windows 审计结果 |
|---|---|
| 版本与工具链 | Autolife 0.1.0。pyproject 声明 Python `>=3.11`、`dependencies=[]`。隔离测试使用 Python 3.13.15。 |
| 入口 | CLI 入口为 `autolife.cli:main`，`__main__` 委派到 CLI。调度入口为 `scheduler.tick_once`、`scheduler.run_forever`，单轮入口为 `loop.round.run_round`。 |
| 源码定位 | 源码目录的 `git rev-parse --show-toplevel` 与 `git rev-parse HEAD` 各退出 128。记录定位证据使用内容快照 SHA-256 `0e71c7a4c914d2ff05a04fe21d3135c5261f53e3aa3e0aec712951a2661620b4`。 |
| 白名单范围 | 96 个文件。`autolife` 下 63 个 Python/SQL 文件、`deploy` 下 3 个文件、`tests` 下 29 个文件，以及 `pyproject.toml`。不跟随符号链接，不遍历运行目录。排除缓存、真实输入、配置、历史、凭据和存档。 |
| 测试前后完整性 | Dot 确认，使用同一份 96 文件白名单，在隔离测试前后分别计算内容 SHA-256，两次均为 `0e71c7a4c914d2ff05a04fe21d3135c5261f53e3aa3e0aec712951a2661620b4`。原白名单文件未改变。 |
| 静态扫描 | Python AST 解析无错误，发现 562 个 `test_*` 定义。执行范围为下文选定的 43 个合成用例。 |
| 许可 | 审计范围内未发现根目录 LICENSE、COPYING、NOTICE 或 pyproject 许可元数据。原核心继续私有保管。公开游戏仓库仅收录适配设计与脱敏证据；公开复制原源码或测试实现须另获许可。 |

内容摘要的复核算法适用于获授权的本地副本。按正斜杠分隔的相对路径排序，每个文件以原始字节计算 SHA-256。逐项拼接 UTF-8 的相对路径、单个 NUL 字节、64 字符小写十六进制文件摘要和单个 LF 字节，再对整个字节序列计算 SHA-256。复核时采用同一白名单和排除策略，并核对文件数。公开记录不附带源文件清单、文件内容或本机路径。

## 轮次、网络边界与静态数据库

- 审计证实 ORIENT → PLAN → BROWSE → APPRAISE → CONSOLIDATE → WRITE → SLEEP 七阶段，以及独立的条件反思。网络包包含 search/proxy 模块，SQLite 仓储独立。
- 静态 `schema.sql` 中找到 23 个应用 DDL 表。在 SQLite 3.50.4 的内存库执行静态 schema 后，`PRAGMA integrity_check` 返回 `ok`。包含内部及虚拟表支撑在内，共有 28 个表名不以 `sqlite_` 开头。未读取真实数据库，生产 schema 及迁移版本留 P3 核验。

## Windows 隔离测试

1. 首轮失败。Windows 隔离解释器无法解析 IANA 时区 `Asia/Shanghai`，该环境未安装 `tzdata`，且项目未声明此依赖。首轮以此故障记录。P3 前须固定部署依赖或受控 IANA 时区数据，并在目标宿主验证。
2. 复跑使用临时白名单源码副本。仅在临时合成测试夹具中放入经校验的标准 IANA `Asia/Shanghai` TZif 数据文件，通过 `zoneinfo.reset_tzpath` 将此次隔离进程的查找范围设到夹具。TZif SHA-256 为 `64ffc2e43a94435a043c040d1d3af7e92d031adc78e7737af1861baa4eeef3e6`。时区数据仅供该隔离夹具使用，运行环境依赖保持原样。
3. 隔离运行采用 `py -3 -I -S -B`，无用户认证环境变量，禁止写入工作区外的数据，并阻断网络和外部进程执行。未启动常驻原系统，模型调用为 0。
4. 用 `unittest discover` 分别选择 `test_loop.py`、`test_scheduler_recovery.py`、`test_reflect.py`。选定的 43 个合成用例合计 11.857 秒，43/43 通过，0 跳过，总体退出 0。测试期间未访问真实数据。临时夹具清理核验为 `True`。

通用复核步骤为在隔离解释器的本地启动程序中准备临时白名单副本及 TZif，按上述摘要验证源与夹具，设置 `zoneinfo.reset_tzpath([夹具时区目录])`，再依次调用 `unittest.TestLoader().discover(临时测试目录, pattern=测试文件名)`。汇总实际运行数、失败、跳过和退出码，并清理临时夹具。原 CLI 参数与原测试实现不属于公开复现说明。

## 与后续门的关系

本证据支持 P0-01 的源码版本定位、入口核查、依赖与许可状况记录、静态 schema 核查和隔离测试能力。P3 的真实兼容迁移、正式授权、部署时区依赖与真实费用验证均待执行。实际生产宿主仍留 P6 核验。P1–P6 正式验收 **NOT RUN**。 [结项状态](../releases/P0_CLOSEOUT.md)
