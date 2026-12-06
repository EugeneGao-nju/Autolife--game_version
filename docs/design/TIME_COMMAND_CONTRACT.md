# TIME 命令与查询契约 v0.1.0-proposed

逻辑动作沿用场景与地图通用信封，下面仅登记动作参数。认证须由可信应用上下文证明管理员授权；世代、世界和时间线先验证，再以 (world_id, timeline_id, world_generation, principal_id, command_id) 检查规范化动作、参数与前置条件。倍率按既约有理数规范化。回放前重新检查读取授权。传输地址与 HTTP 映射由 ADR-006 确定。

|动作|参数与前置条件|提交及回执|
|---|---|---|
|time.pause|expected_clock_revision，RUNNING|持久登记控制意图和 cutoff，进入 QUIESCING，关闭接纳；同 ID 重读控制进度，完成后固定终态 applied + checkpoint_ref。失败持久报告，继续保持围栏。|
|time.resume|expected_clock_revision，PAUSED 且恢复验证通过|建立新锚点，原子发布 RUNNING、clock_revision 及回执。STOPPED、FAULTED 必须先通过恢复流程。|
|time.set_rate|expected_clock_revision, numerator, denominator；RUNNING 或 PAUSED|运行中先在控制栅栏用旧倍率核算到采样边界并清算已开放 tick，再安装新倍率；暂停中不累加。保持旧额度及分数。倍率、历史、回执原子提交。|
|time.snapshot|授权世界、时间线、世代，无命令 ID|普通视图给 committed_tick、日历和昼夜、可公开的暂停状态及作用域标记。管理视图可报告目标、水位、债务、会话和 open_tick，部分结果须明确标注。|

示例参数为 `{"expected_clock_revision":7,"numerator":3,"denominator":1}`。已应用回执包含 command_id/status/world_generation/clock_revision/change_id；持续处理中返回 accepted。网络结果不明重用原 ID；真实业务拒绝可持久存回执。命令 ID 内容冲突 COMMAND_ID_REUSED，旧世代 GENERATION_CONFLICT，版本冲突 REVISION_CONFLICT，未授权 UNAUTHORIZED，参数非法 INVALID_SCHEMA，状态冲突 TIME_STATE_CONFLICT。TIME_PAUSED、TIME_SETTLING、DEPENDENCY_UNAVAILABLE 为候选临时状态，外部以授权可见诊断返回。普通写入的冻结场景版本和依赖契约继续生效。快照与领域数据同读取快照，禁止把开放 tick 后态冒充完整视图。

### TIME-ORDER/2
客户端信封不接纳 order_key_version、priority_class、hard_boundary_order、accepted_sequence 或任选有效 tick。TIME 由已登记的可信事件类型产生完整键；管理快照的水位及接纳下界均标注顺序版本。运行恢复遇未决前缀、未知/混合版本或旧开放切点时保持关闭，按 TIME_DATA_CONTRACT 的 TIME-ORDER/2 验证。
