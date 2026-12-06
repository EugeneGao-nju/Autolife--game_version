# 感知离线参考断言

状态为 **Proposed / P0 Design Candidate**。从仓库根执行：

```sh
python3 -B -m unittest discover -s prototypes/phaser-spike/tests/perception_reference -v
```

仅 Python 标准库与内存合成数据，参考模型不连接游戏、认知、网络或正式数据。每个测试方法为独立用例，期望值为显式常量或两组约定等价的公开观测。几何、授权、知识、缺失、事件、生命周期、安全与容量分别由七个测试类覆盖。配对夹具同时改变隐藏对象、事件和私人内容，正文与元数据等价是预期，另验证真实行动通用结果允许差异。参考令牌仅用元组表达绑定，内存投递表达状态结果，生产协议、并发与计时另走工程验收。
