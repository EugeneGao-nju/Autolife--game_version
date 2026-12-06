# ACTION P0 离线合成夹具

v0.1.0-proposed。自仓库根执行，Python 3 标准库即可。

```sh
python3 -B -W error prototypes/phaser-spike/tests/action_p0/test_action_reference.py
python3 -B -W error prototypes/phaser-spike/tests/action_p0/test_action_reference.py Acceptance.test_A41_sqlite_each_write_rolls_back Acceptance.test_A42_watermark_cannot_skip_predecessor
```

所有角色、地点、事件和写入均为虚构夹具。SQLite 探针在临时目录建库，按类别注入真实 SQLite 触发器中止，使用独立读连接检查回滚，关闭重开验证提交及重放。无服务或网络。Actions/Transit/Grid 等类只模拟有限输入，认证、权限、有效时钟、地形、合法候选、跨库投递和认知接口均用替身或合成状态。并发回执用进程内锁，投递键去重用集合；跨进程锁、真实接收方副作用与恢复留给工程验收。矩阵见 [ACTION_ACCEPTANCE](../../../../docs/test/ACTION_ACCEPTANCE.md)。
