# TIME 数据及事件契约 v0.1.0-proposed

逻辑格式 schema_version=1。权威记录按 world_id/timeline_id/world_generation 分区，包含版本及唯一键。沿用场景契约的精确 JSON 整数和 UTF-8 ID 校验。跨语言传输的纳秒大整数及分数分子分母使用规范十进制字符串（非负、无符号和多余前导零），其余 tick、版本和序号遵循安全整数上限，溢出冻结并提交迁移审批。UTC 统一 RFC3339 UTC，单调读数仅在同一会话比较。拒绝未知核心字段和事件版本，版本迁移在隔离联合副本校验。

|记录 / 键|必要字段|约束|
|---|---|---|
|WorldClockState / 分区|schema_version, clock_revision, committed_tick, tick_duration_ns, rate_numerator, rate_denominator, fractional_remainder, calendar_offset_ticks, runtime_state, last_checkpoint_id|分数为 [0,1) 内的既约分数，倍率正分母、既约且在界内。clock_revision 仅配置和控制状态成功变化递增；推进用 committed_tick。|
|SettlementBoundary / 分区|committed_tick, open_tick, settlement_watermark, admission_frontier, sealed_frontier, last_change_id, credited_target_tick|未打开时 open_tick=null；封口截至 committed_tick；水位 null 或最后事件完整键，可位于未封口 tick。admission_frontier 是严格下界，包含封口 tick 和开放 tick 内已越过排序键。credited_target_tick 只记录已持久额度，不作为查询时间。|
|ScheduledEvent / event_id|clock_domain, effective_tick, priority_class, accepted_sequence, event_type, owner_domain, action_id, dependency_refs, payload_version, payload, phase, cause_event_id|时钟域 WORLD；COGNITION 使用单独桥接队列和有效纳秒截止。action_id 可空；依赖引用有域、ID、版本。phase=pending/settled；取消通过有序终结，留下去重记录。|
|CognitionClockState / agent_id|timeline_id, baseline_age_ns, effective_elapsed_ns, subjective_day_length_ns, runtime_state, checkpoint_ref, legacy_time_mapping_version|认知数据由桥接保存；主观年龄为两项和，默认日长 28800000000000ns。分支继承基线，历史映射可追溯。|
|RuntimeSession / runtime_session_id|writer_fence, started_at, ended_at, startup_kind, continuity_source, checkpoint_ref, last_durable_sample_id|monotonic_anchor 仅驻内存；围栏更新使旧实例失权，最后采样凭证须与额度同提交，重复不可累加。|
|RateChanged / change_id|command_id, effective_boundary, previous_rate, rate, fractional_remainder, change_id, recorded_at|旧倍率先结算至采样边界，保留原分数；失败不发布。|
|PauseReceipt / command_id + principal|status, cutoff, checkpoint_ref, pending_obligation_cursor, cognition_checkpoint_ref, change_id, recorded_at|accepted 可供授权轮询；applied 以检查点已验证及 PAUSED 为准。|
|RecoveryCorrection / recovery_id|source=recovery_environment_correction, recorded_at, effective_tick, verified_downtime_ns, rule_version, changes, change_id|approved whitelist 与隔离装饰字段双重过滤；单恢复 ID 一批，禁止触发普通领域订阅或经历；空批记录无效果。|
|JointCheckpoint / checkpoint_id|parent_ref, source_commit, world_cursors, boundary, clock_ref, pending_event_digest, obligation_digest, cognition_cursors, inbox_outbox_cursors, unsettled_delivery_phases, receipt_cursor, file_hashes, schema_versions, verified_at|绑定 0 的人格、记忆、身份、状态及必要世界数据。读取副本逐项核对，失败保留旧权威。|

## 接纳和历史

排序键为 (effective_tick, priority_class, accepted_sequence, event_id)，ID 比较用 UTF-8 字节。ACTION 在同批次以接受序号、actor_id、action_id 决定竞争顺序，再按该顺序分配稳定事件序位。动态同刻事件必须严格晚于因果父项和当前接纳下界。封口后只能安排未来事件。崩溃重放由事件 ID 和终结身份关联，拒绝重复载荷冲突。

事件类型初始登记为 expiry/rule_boundary（10）、arrival/action_terminal（20）、world_write（30）。过去并无合法排期的普通命令不能指定补写 tick。payload 由 owner_domain 白名单及版本解码，不执行动态代码。域处理器返回业务终态或可重试基础设施错误，前者按 X1 提交，后者回滚。历史记录保留来源、因果 ID、effective_tick、recorded_at、变更前后受影响版本、终态与 change_id。控制变更及恢复校正在专用控制事务处理；任何会改世界的校正必须占用新合法世界序位。若恢复边界完全封口，则等到新会话首次有效额度，先处理已有前序义务再提交独立校正事件，无法满足则记跳过。

Outbox 持久键严格为 (world_id, timeline_id, event_id, recipient_id, consumer_kind, effect_domain)。generation 用于写权限围栏，保留上述效果键。按真实收件者分别持久化义务；当前授权拒交只关闭该项。Inbox 键与副作用同事务。ACK 丢失查已持久效果，Markdown 阶段另外协调检查点。
