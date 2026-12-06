# 认知桥接 P0 离线参考验收 v1.0.0-rc.1

**Proposed / P0 Design Candidate**。仅使用合成记录、脚本化模型、临时 SQLite/文件和虚拟时钟。脚本所在目录沿用 AGENTS.md 与既有场景审查探针的归属。

```sh
python3 -B prototypes/phaser-spike/tests/cognition_bridge_review/test_cognition_bridge_reference.py
```

同一命令执行下列 28 组，逐项实际均为 unittest `ok`，总退出码 **0**。执行文件给出每条精确输入和比较值。此处列出关键正反向输入与预期。

| 编号 | 输入及预期 | 实际 |
|---|---|---|
| AT-CB01 | 全七阶段与仅前三阶段；回放顺序一致，提前终止无补齐 | PASS |
| AT-CB02 | 已取得 paper，w 提案接受后失败；资料仍在，无新评价 | PASS |
| AT-CB03 | paper 采集后尝试先记忆、评价未通过、评价通过未提交记忆、再提交；三类事实各自成立 | PASS |
| AT-CB04 | PLAN、REFLECT、WRITE；仅 PLAN/WRITE 进入清醒上下文 | PASS |
| AT-CB05 | paper acquired / timeout failed；只创建 paper 映射 | PASS |
| AT-CB06 | paper v1、重投 v1、v2；保留单一书目并更新 v2 | PASS |
| AT-CB07 | 容量 1，副本等待；删实体保留资料，旧意图不复活；无权副本拒绝，授权副本重试仅一份 | PASS |
| AT-CB08 | diary 默认不可读；明确授权后可取正文 | PASS |
| AT-CB09 | walk 在途拒绝并发 read；无关中断无效，匹配中断后接纳 read | PASS |
| AT-CB10 | b 冒充 a 拒绝且无在途；a 合法请求接受 | PASS |
| AT-CB11 | 视觉成功不能提交；权威成功后视觉失败不覆盖 | PASS |
| AT-CB12 | none、obstruction、blocked、visible-empty、seen-elsewhere、verified-deletion 区分；无权一律未知 | PASS |
| AT-CB13 | 现实外采、虚拟观察、虚拟告知、认知推理各保留两轴；拒绝未登记来源 | PASS |
| AT-CB14 | 现实采集可提供候选事实证据；虚拟观察与现实推理不能直接证明 | PASS |
| AT-CB15 | 有证据且无编辑提案完成评价；无证据改写请求拒绝；人格保持 | PASS |
| AT-CB16 | 非安全窗口或无预算待评、无编辑权拒绝；全部满足才改写合成状态 | PASS |
| AT-CB17 | 同 event 不同收件者、消费类别、世界、效果各生效；同键异载荷拒绝，最终 Inbox/效果/ACK 各 5 | PASS |
| AT-CB18 | 提交前异常/重开 (0,0,0)，提交后丢 ACK (1,1,0)，撤权拒交仍保留效果，再授权与重复交付 (1,1,1) | PASS |
| AT-CB19 | 已有 ACK 的旧世代拒绝，错线拒绝；分支独立新事件可接收 | PASS |
| AT-CB20 | 缺阶段拒绝；准备后替换故障，重开依目标哈希提交；第三种哈希拒绝 | PASS |
| AT-CB21 | 无权恢复无事件；授权局部恢复换场景、追加事件且记忆不回滚 | PASS |
| AT-CB22 | projection-echo 不生成新材料；实际采集产生映射 | PASS |
| AT-CB23 | 仅有派生物权限仍拒绝，来源和派生物均获准才读取 | PASS |
| AT-CB24 | 两世界只差私有正文，有权时预热缓存，撤权后资源、缓存、版本、游标、错误、回执及订阅结果均等价于未知，公开数据保持可读且等价 | PASS |
| AT-CB25 | 拒绝 SQL、文件、存档、后台及文本提权意图；允许获准 walk | PASS |
| AT-CB26 | 3 个运行单位、30 个停机单位、1 个恢复单位；停机无进度与追补，按实际运行恢复 | PASS |
| AT-CB27 | 12 个相同调度单位、倍率 1×/3×；世界 tick 12/36，替身刻度均为 3、6、9、12 | PASS |
| AT-CB28 | 常用 Python socket/解析连接入口失败型替身，虚拟调度只使用脚本化模型；真实模型及搜索调用 0 | PASS |

事务用例注入 Python 异常并重开 SQLite 连接验证持久结果。文件用例真实替换临时合成文件并校验哈希。此证据覆盖指定 P0 语义切片。多进程争用、整机掉电/刷盘、跨库撤权屏障、未决模型结果处置、旧核心真实分支、正式协议计时差分和完整联合检查点留工程验证。读面测试比较本地合成响应，HTTP 重定向、条件请求和后台分区仍受 G-S04A/B 门约束。
