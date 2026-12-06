# Repository Layout — 仓库目录与文件管理规范

版本：0.1.0；状态：目录基线。与总体技术设计一致；具体框架仍处于 P0 预研。

## 目录责任

- `client/`：正式 Phaser 客户端；P0 不在此目录写原型。
- `server/world/`：正式世界领域逻辑，场景、实体、坐标、动作。
- `server/application/`：正式应用服务与 API。
- `server/agent_adapter/`：原 Autolife 认知适配器；不得存放真实认知数据。
- `server/persistence/`：存储实现和迁移脚本。
- `server/runtime/`：正式调度、监控和运行入口。
- `contracts/`：跨模块协议、JSON Schema 与版本约定。
- `assets/maps/`：正式地图模板和可分发地图资源。
- `assets/sprites/`：正式角色与物件素材。
- `assets/audio/`：许可明确的音频素材。
- `assets/ui/`：正式界面素材。
- `docs/adr/`：架构决策记录。
- `docs/requirements/`：需求及验收条件。
- `docs/design/`：详细系统与场景设计。
- `docs/test/`：测试报告及预研验证报告。
- `docs/releases/`：版本说明和交付记录。
- `tests/unit/`：正式单元测试。
- `tests/integration/`：正式集成测试。
- `tests/e2e/`：正式端到端测试。
- `tests/fixtures/`：仅合成或获准公开的测试数据。
- `tools/`：开发、检查、打包辅助工具。
- `deploy/`：正式部署配置与脚本，不含密钥。
- `.github/workflows/`：正式持续集成配置；待 P0 验证后启用。
- `prototypes/phaser-spike/client/`：P0 Phaser、TypeScript、Vite 客户端，包括前端依赖清单与锁文件。
- `prototypes/phaser-spike/server/`：P0 FastAPI、模拟认知和 SQLite 存储实验，包括后端依赖清单。
- `prototypes/phaser-spike/assets/`：P0 占位地图及许可明确的素材。
- `prototypes/phaser-spike/tests/`：P0 pytest、Playwright 等测试及合成夹具。

## P0 固定工作区

原型根为 `prototypes/phaser-spike/`。在这里建立 README、依赖、入口和运行脚本；前端、后端及测试不得混入正式工程目录。正式开发通过阶段门后，审核原型中哪些代码迁移到正式目录，不自动将原型变成生产实现。

## 本地部署与云端开发

GitHub 是源代码的统一管理中心。Codex 在云端检出该仓库；不使用任何固定 Windows 盘符。负责人未来可选择 D 盘某个项目根目录进行本地检出及运行，具体绝对路径尚未确定。禁止假定现有旧项目已经迁移。默认工作数据根为项目下 .runtime/，亦可通过配置指定同一 D 盘下的独立数据根。开发和运行环境分离。

项目内依赖、临时数据、构建及缓存优先归入对应模块或 .work/；依赖工具自身的系统缓存可能由宿主控制。真正需要降低 C 盘占用时，须在本机单独核查 SDK、包缓存、工具链与环境变量，取得授权后再迁移。当前文档和目录提交不会改变本机文件。

## 数据规则

公开源代码仓库不存放真实记忆、对话、API key、世界存档及运行日志。私有存档仓库用于一致性快照，不是实时数据库。备份频率、容量、保留策略及权限由 ADR-005 确定。测试使用合成数据。所有路径、密钥及运行参数通过配置注入。

## 当前阶段

仅建立目录骨架、忽略规则和 Codex 指令。未安装依赖，未创建游戏代码，未执行测试，未修改生产状态。

P0 的当前评审和工作包证据见 [结项候选](releases/P0_CLOSEOUT.md)。本节上一段保留目录基线初建时的说明。
