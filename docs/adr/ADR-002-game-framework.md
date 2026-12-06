# ADR-002 客户端引擎与语言

状态：P0 Phaser Web 选型已获负责人批准（北京时间 2026-12-06）。生效条件及参考配置见[结项批准记录](../releases/P0_CLOSEOUT.md)。

## 背景与约束

Autolife 需要浏览器可测试的等距箱庭、跨场景交互和独立常驻的 Python 后端。P0 只使用合成事件和占位素材。

## 候选

- Phaser + TypeScript：Web 分发、Vite 构建和浏览器自动化直接。需要自行定义逻辑网格、渲染锚点和地图导入契约。
- Godot 4.x：具备原生编辑器和等距 TileSet。Web/Android 导出、云端无头测试与 Python HTTP 集成成本需要实测。

## 已批准的 P0 选型

采用 Phaser + TypeScript 作为首期 Web 垂直切片的工具链。使用逻辑网格和 HTTP 协议隔离渲染与服务，地图以直接 JSON 为原型运行契约，Tiled 可作为后续编辑源。

## 后果与回退

需要维护 Tiled 内容转换及校验，并评估复杂遮挡和触摸体验。若地图维护成本或目标设备性能无法达标，开展等价 Godot 原型，沿用 HTTP、逻辑坐标和合成测试数据。回退不涉及真实存档迁移。

## 比较证据

见 [P0-02 技术验证报告](../test/P0-02-PHASER-SPIKE-REPORT.md)。Godot 本次仅做文档对照，未构建或运行。

P0 候选补测覆盖可核对的 2 vCPU / 8 GiB Chromium 桌面及模拟触摸约束，包含两场景绘制、暖切场和构建体积。4 GiB 硬上限与 Android 实机未验证。见 [Web 最低参考环境](../test/P0_WEB_REFERENCE_BENCHMARK.md)。
