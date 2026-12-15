# Qoder · V2 实验世界只读观察

沿用原 Qoder 宿主及它已经打开的实验存档，在同一台电脑另开终端。不要在原工作区切分支、覆盖未提交内容或再启动一个写入进程。另选空目录的上级目录，使用 Node 24：

```
git clone --depth 1 --branch feat/v2-zero-observer https://github.com/EugeneGao-nju/Autolife--game_version.git autolife-watch
cd autolife-watch/prototypes/phaser-spike
node server/watch-zero.mjs 3010 3011
```

在那台电脑的浏览器打开 http://127.0.0.1:3011/ 。第一个端口改为旧宿主的实际 HTTP 端口，第二个是仅本机访问的观察端口。Ctrl+C 只停止观察。切换实验档时刷新页面重建基线。

兼容依据是 handoff/zero-v2-qoder 的 b73b816 公共协议：原有 stdin observe/wait/preview/commit 继续由原宿主处理；观察进程只 GET /state，要求 zero=true、navigation=2 和 m.items 内含 p/k。不会读取 SQLite、启动模型或创建存档。若 Qoder 私有改版没有该端点，页面会显示未连接；不要用普通游戏端口或伪造数据替代。请让原宿主仅在本机公开兼容只读视图。

显示的是原宿主当前实验档的物件分布，不是新版聚落或地形试玩存档，不做合档或反向写入。只展示最近一次可见差异，轮询可能漏掉中间变化，不验证决策来源。未进行运行测试。
