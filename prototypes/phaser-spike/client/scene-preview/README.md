# Autolife · S001 起居书房和 S002 走廊

本入口是基准 `2e7cb87a687b52e4a66fab120b1148da45e23647` 上的 Phaser Web 合成预览。P0 结项与 P1 启动分别授权。切片位于原型的独立入口，正式地图、场景注册表和权威移动事务仍需通过阶段门。参见 [P0 结项记录](../../../../docs/releases/P0_CLOSEOUT.md)、[目录规范](../../../../docs/REPOSITORY_LAYOUT.md)、[冻结地图规范](../../../../docs/design/MAP_SYSTEM.md)和[场景验收规范](../../../../docs/test/SCENE_ACCEPTANCE.md)。

## 运行

以下命令从仓库根执行。使用 Node 24、现有 npm 锁（Phaser 3.90.0、TypeScript 5.8.3、Vite 7.3.8、Playwright 1.58.2）和系统 Chromium。浏览器测试可通过 `CHROMIUM` 指定可执行文件，通过 `PREVIEW_URL` 指定服务。

```sh
cd prototypes/phaser-spike/client
npm ci --cache ../.work/scene-preview/npm --no-audit --no-fund
node --test ../tests/scene-preview/model.test.ts
./node_modules/.bin/tsc -p scene-preview/tsconfig.json
./node_modules/.bin/vite build --config scene-preview/vite.config.ts
./node_modules/.bin/vite preview --config scene-preview/vite.config.ts --host 0.0.0.0 --port 4173 --strictPort
```

生产预览监听后，从同一目录的另一终端执行 `node ../tests/scene-preview/browser.mjs`。路由为 `/?scene=S001` 和 `/?scene=S002`。方向键或 WASD 移动，单击检视地面格。场景选择和重新加载均恢复出生点并重置前墙、镜头和拾取状态。截图和本地构建输出写入 `prototypes/phaser-spike/.work/scene-preview/`。

## 地图和素材

[scenes.json](../../assets/scene-preview/scenes.json) 是合成夹具。地面统一使用 64×32 投影，顶点按冻结契约相对格中心各减 0.5。墙边只占单位边界，墙高 64 px，沿地面法线的墙顶投影厚度 6 px，前墙剖面高 11 px。S001 门槛在前墙剖面中展示石材和暗金嵌条，S002 后墙完整显示门拱。两个门槛允许驻足，移动到边界外统一拒绝。未来到达坐标只记录在夹具里。走廊远端保留封闭边。0 只保留出生坐标。

[art.ts](art.ts) 内的原创建构图形是墙石及门槛、木板及石板、家具及桌灯、织物、壁饰及角色的占位素材。统一从屏幕左上方取高光，图形空白处透明，画布最近邻采样。石墙与门槛将来可替换为经许可审查的石材素材，家具和人物可按现有视觉组件和脚底锚点换图。仓库切片未引入 Stone Soup 或其他第三方图像。桌灯与桌面共享一个视觉组件，家具占用来自逻辑锚点和相对格。前墙饰件随剖面裁去。

排序对绘制范围相交的组件构建支持格依赖，再做稳定拓扑排序。当前家具拆为单格支持组件，预览只提供 0° 画稿，其他角度配置会被拒绝。前墙剖面、透明度和显隐仅影响画面。位置由共享合成校验器即时确认，移动无插值与权威预留。本地夹具与正式 JSON Schema 的生产校验链路仍需后续阶段验证。正式 Portal 注册、持久化、认知及其他模拟系统均超出本切片。

## 预览验收

环境为 Node 24.22.3、Chromium 156.0.8078.79。截图使用相同的 1280×800、DPR 1 浏览器视口和 1000×520 逻辑画布。两张全景均为 ×1 镜头。单元测试 6/6，TypeScript 检查、Vite 生产构建和 Chromium 脚本退出码均为 0。构建脚本输出的应用 JS 为约 1.22 MB（gzip 约 340 kB），Vite 提示超过默认 500 kB 单块阈值。

| 编号 | 结果 | 证据 |
| --- | --- | --- |
| A01 | PASS | 单测验证尺寸、出生点、门边及全部 13 个独立占用格 |
| A02 | PASS | Chromium 按键到达 S001 门槛 |
| A03 | PASS | 在门槛向外移动拒绝，位置保持 `(6,9,0)`，见 `S001-boundary-cut.png` |
| A04 | PASS | 桌前移动被拒绝，见 `S001-desk-rejected.png` |
| A05 | PASS | 书架前移动被拒绝，单测及 Chromium |
| A06 | PASS | 休息角外侧移动被拒绝，单测及 Chromium |
| A07 | PASS | 单测检查对角、非整数、非零 z、非有限值与超范围 |
| A08 | PASS | 单测四向遍历覆盖门槛、全部交互候选和 0 的预留出生点 |
| A09 | PASS | 桌灯组件与角色前后顺序反转，角色外套可见像素 19 与 140，见 `S001-occlusion-behind.png`、`S001-occlusion-front.png` |
| A10 | PASS | 半透明、隐藏前墙后仍拒绝越界，见 `S001-boundary-transparent.png`、`S001-boundary-hidden.png` |
| A11 | PASS | 直接访问 S002，三格主通道连通，前后边界拒绝，见 `S002-corridor.png`、`S002-sealed-end.png` |
| A12 | PASS | 单测拒绝重叠、越界占地、非法出生点及出生点与门槛重合 |
| A13 | PASS | 单测覆盖半开边界与画布偏移，Chromium 通过真实 CSS 鼠标坐标拾取，见 `S001-camera-picking.png` |
| A14 | PASS | 来回选择重载，复位位置，显示对象稳定为 S001 61、S002 42，无 Chromium 控制台或资源错误 |
| A15 | PASS | 6 个 Node 单测、独立类型检查、生产构建及 Chromium 运行通过，遍历 S001 的 107 格和 S002 的 70 格 |

正式 P1、P2 和 P4 阶段门 **NOT RUN**。
