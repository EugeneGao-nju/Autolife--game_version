# AGENTS.md — Autolife 仓库开发约束

适用于仓库根目录及全部子目录。执行任何工作前，阅读 docs/TECHNICAL_DESIGN.md 和 docs/REPOSITORY_LAYOUT.md，再读取相关 ADR。仓库目录是统一工程边界，不得自行另建平行工程。

## 当前任务范围
- 当前阶段 P0；技术预研全部代码放在 prototypes/phaser-spike/，不得在正式 client/、server/、assets/、tests/ 提前写入正式实现。
- P0 前端置于 prototypes/phaser-spike/client/，后端和模拟智能体置于 prototypes/phaser-spike/server/，占位素材置于 prototypes/phaser-spike/assets/，测试置于 prototypes/phaser-spike/tests/（引擎要求与源文件相邻的测试可例外，须说明）。
- 原型使用说明：prototypes/phaser-spike/README.md；验证报告：docs/test/P0-02-PHASER-SPIKE-REPORT.md；决策草案：docs/adr/ADR-002-game-framework.md。
- CI 如需预研，仅在预研分支添加针对原型的 workflow；不得擅自合并或宣称通过正式阶段门。
- 预研分支 spike/p0-02-phaser；从最新 main 建立或同步，保留已有修改。结束时提交成果并创建 PR，禁止自行合并。

## 文件与环境
- 使用仓库相对路径或基于仓库根解析的路径；禁止硬编码 C:/、D:/、E:/、用户名、云环境绝对路径。
- 所有项目源码、配置模板、脚本、资源、测试及依赖锁文件归入本仓库指定目录。不要在仓库外创建永久项目副本。
- 原型 node_modules 位于其 client 目录，Python 虚拟环境位于原型 .venv；构建输出、缓存、临时数据库、日志、测试报告机器产物统一位于原型目录内或其 .work/ 下，均不提交。工具自带临时目录或托管系统缓存如不可配置，允许使用并记录，不得声称完全无外部写入。
- 正式阶段依赖与产物按对应模块放置；运行数据使用根目录 .runtime/（忽略跟踪）或显式配置的外部数据根目录。不得擅自改变本地运行数据位置，不得在云端复制真实存档。
- 真实认知数据、世界存档、快照及密钥禁止进入此公开仓库。私有存档仓库仅在负责人明确授权后同步；不把 Git 仓库当实时数据库。
- 不提交 node_modules、虚拟环境、构建输出、日志、缓存、实际数据库、密钥和个人数据。仅提交许可明确的素材及可复现合成测试夹具。
- 任何新增顶级目录、改变模块归属或跨仓库迁移必须先提出理由并取得负责人批准。

## 交付
- 每次报告修改文件、依赖版本、测试命令及退出状态、阻塞、未验证项、工作区状态、提交 SHA 和 PR 链接。
- 默认测试不得调用真实付费 API，不修改生产数据或主机设置。
- 不删除测试来伪造成功，不覆盖其他人的未提交变更。
- 目录骨架的 .gitkeep 不代表实现；空目录首次有正式文件时可删除对应 .gitkeep。
