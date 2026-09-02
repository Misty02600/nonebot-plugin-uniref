# PLAN-0003：从持久化 Ref 查询当前 Uninfo 实体资料

| 状态 | 优先级 | 最后更新 |
| --- | --- | --- |
| 讨论中 | 中 | 2026-09-02 |

## 背景

UniRef 当前只持久化实体身份。业务从数据库恢复 `UserRef` 或 `SceneRef` 后，可以比较、编码或在受支持时
转换成 Alconna `Target`，但不能通过 UniRef 查询当前昵称、头像、场景名称等 Uninfo 资料。

这项能力不应被定义成反序列化：Ref 没有保存事件发生时的资料快照。目标是使用 Ref 中的稳定身份坐标和
调用方提供的 Uninfo `Interface`，尽力查询当前 `User` 或 `Scene`。本计划只记录后续路线，当前不实施。

## 当前设计与能力边界

### 已核对的实现

- `src/nonebot_plugin_uniref/__init__.py` 当前没有 Ref 到 Uninfo 实体的查询入口。
- `src/nonebot_plugin_uniref/refs.py::UserRef` 与 `SceneRef` 只保存身份值，不拥有 Bot、网络或缓存状态。
- `src/nonebot_plugin_uniref/_platforms/telegram.py` 与 `qqapi.py` 已能从 namespace 和实体自身 ID 恢复
  Topic、QQ 群成员和 QQ 频道用户的局部作用域；这些坐标足以翻译成 Uninfo 查询参数。
- Uninfo 0.11.1 的 `Interface` 已提供 `get_user()`、`get_scene()` 和 `get_member()`，并绑定一个具体 Bot。
  查询会先读取按 Bot 保存的短期进程内缓存，再调用对应 Adapter 的 Fetcher；平台请求异常通常直接传播。
- `ref_to_target()` 只构造投递路由，不访问平台。资料查询需要在线 Bot、权限和平台 API，因此不能沿用其
  同步、确定性的成功语义。

### 当前平台实际能提供什么

下表来自当前锁定的 Uninfo 0.11.1 与开发依赖中的 Adapter 实现，不把短期缓存命中视为持久保证。

| Ref family | 当前可查询程度 |
| --- | --- |
| QQClient User、private/group Scene | OneBot V11 与 Milky 均有直接资料查询；群名片和角色仍需额外场景坐标查询 Member |
| Telegram User、private Scene | 尽力查询，平台不可见或请求失败时可能没有资料 |
| Telegram group Scene | 可查询 Chat ID 与标题 |
| Telegram Topic Scene | Ref 足以恢复 Chat/Thread 父子身份，但 Uninfo 只查询 Chat；不验证 Topic 存在，也没有 Topic 专属资料 |
| Telegram `GUILD` parent Ref | Uninfo 不能单独查询；UniRef 不把它改写成 `GROUP` 兜底 |
| Discord User、private/Guild/Channel Scene | 可查询；直接查询 Channel 时返回的 Scene 不带 Guild parent，Group DM 当前不支持 |
| QQAPI C2C User、群成员 User | 当前 Fetcher 只产生稀疏合成对象，不执行可验证的用户资料查询 |
| QQAPI private/group Scene | 除短期事件缓存外没有查询实现 |
| QQAPI 频道用户、Guild/Channel Scene | 频道用户可通过 Guild Member 查询；Guild 和 Channel 可直接查询 |
| 飞书 User、private/group Scene | 可查询；用户/private 需同 AppID，群需要执行 Bot 对 chat 可见，并受平台权限约束 |

Uninfo 的 QQAPI user cache 只使用 Bot 与原始 user ID 建键，不区分 C2C、群成员和频道用户 family；未来实现
不能把该缓存结果当作跨 family 的身份确认。Telegram Fetcher 返回的远程头像 URL 还可能包含 Bot Token，
查询文档必须明确它不能未经处理直接持久化或对外暴露。

## 技术路线

### 目标行为与约束

未来增加两个窄的异步公开入口，其最终命名见 D-001：

```python
async def fetch_user(ref: UserRef, interface: Interface) -> User | None: ...
async def fetch_scene(ref: SceneRef, interface: Interface) -> Scene | None: ...
```

- `Interface` 已绑定 Bot；入口不再接受 `bot`、`event`、`session` 或 `SceneType`。
- 先验证 Interface 的 Adapter、scope、AppID 及 Feishu/Lark 产品边界，再解析 Ref；不把 App-local Ref 交给
  错误应用查询。
- 对兼容且受支持的 Ref，准确翻译为 `Interface.get_user()`、`get_scene()` 或内部所需的 `get_member()`
  参数。QQAPI 频道用户查询 Member 后只返回其中的 `User`；群成员是否把上游合成 Member 视为查询结果，
  由 D-002 决定。
- 返回的是查询时尽力获得的 Uninfo 模型，不保证实体存在、资料完整、与事件时快照相同或包含完整 parent
  树。局部作用域来自 `ref.namespace`，`ref.id` 仍是被查询实体自身的 ID。
- 合法但当前没有资料查询能力的 Ref 返回 `None`；namespace、ID 格式或 Interface 不兼容属于调用错误，
  在平台请求前抛出 `ValueError`，不增加查询专用异常；权限、网络和 Adapter API 异常保持可见，不伪装成
  `None`。
- 查询入口不修改 Ref，也不改变 `RefContext`、codec 或 `ref_to_target()` 的现有语义。

第一版明确不包含：公开 Member 查询、自动选择在线 Bot、全量枚举用户或场景、持久资料缓存、直接调用各
Adapter API 绕开 Interface、修补 Uninfo 的资料或 parent 缺口，以及 Provider/Protocol/动态 Registry。

### 实施步骤

| 顺序 | 改动 | 主要实现位置或符号 | 关键约束 | 预期结果 |
| ---: | --- | --- | --- | --- |
| 1 | 建立单一的 Ref→Uninfo 查询桥接，并复用现有平台 parser | `src/nonebot_plugin_uniref/uninfo.py`；`_platforms/telegram.py`、`qqapi.py`、`feishu.py` | 不把查询职责放进 Ref 值对象或 `RefContext` | Ref 可转换为正确的 Interface 查询坐标 |
| 2 | 实现 Interface 兼容性和 authority 校验 | `_platforms/context.py` 中的现有来源规则及各平台校验函数 | 查询边界与身份生成边界一致；不依赖短期缓存证明 family | 错误 Bot/App 在请求前被拒绝 |
| 3 | 按平台落实真实查询、部分结果与不支持分支 | 各 `_platforms/*.py`；Uninfo `Interface` | 不扫描全量资源，不纠正上游 SceneType，不把合成对象宣传为真实资料 | 各 family 的结果符合支持矩阵 |
| 4 | 公开导出并同步最小用户文档 | `src/nonebot_plugin_uniref/__init__.py`、`README.md`、`docs/architecture/overview.md`、`platform-support.md` | 示例只表达 Ref、Interface、可空结果；说明查询不是反序列化 | 用户能判断何时需要另存资料快照 |
| 5 | 添加通用和逐平台测试 | `tests/test_plugin.py`、现有 `tests/platforms/test_*_uninfo.py` | mock Interface/Fetcher，禁止真实网络；同时覆盖现有 Ref/Target 不退化 | 公开契约与平台边界可自动验证 |

## 待确认事项

### D-001 · P1 需要讨论：公开入口采用什么名称

- 影响范围：顶层导出、README 示例和后续兼容性。
- 建议方案：使用 `fetch_user()` / `fetch_scene()`，明确表达它们包含异步 I/O 且可能没有结果。
- 备选方案：使用 `query_*()`；不建议使用 `to_*()` 或 Ref 实例方法，避免被理解成同步、确定性的模型转换。
- 确认结果：待实施前确认。

### D-002 · P1 需要讨论：QQAPI 稀疏合成对象是否算查询成功

- 影响范围：QQAPI C2C 用户、群成员，以及调用方对非 `None` 结果的理解。
- 建议方案：没有可验证平台查询时返回 `None`；Ref 本身已经表达身份，不再返回无法证明实体存在的空壳
  `User`。频道 Guild Member 查询仍正常返回当前 User。
- 备选方案：忠实返回 Uninfo 的稀疏对象，但必须把“非 `None` 不代表存在或资料已查询”写入公开契约，并
  处理 QQAPI user cache 不区分 ID family 的风险。
- 确认结果：待实施前确认。

## 完成标准与验证

| 验收项 | 覆盖条件或输入 | 预期结果 | 验证方式 |
| --- | --- | --- | --- |
| 查询坐标正确 | 普通 ID，以及 namespace 限定作用域的 Telegram Topic、QQAPI 群成员与频道用户 | 调用正确的 Interface 方法，并按平台拆出 child、parent、authority 与 user ID | 扩展各平台 Uninfo 测试，断言 mock 调用参数 |
| Interface 边界正确 | 错误 Adapter、scope、QQ/飞书 AppID、Lark Bot | 在平台请求前明确失败 | 平台参数化单元测试 |
| 资料语义诚实 | 平台返回完整、部分、`None` 或抛出权限/网络异常 | 不伪造完整资料；`None` 与上游异常按契约保留 | fake Fetcher 覆盖四类结果 |
| 已知缺口不被隐式兜底 | Telegram `GUILD` parent、Discord Group DM、Discord Channel parent、QQAPI private/group Scene | 不改写类型、不全量扫描、不把缓存偶然命中写成保证 | 对应平台回归测试 |
| 既有能力不退化 | Ref 提取、codec、`RefContext` 与 `ref_to_target()` | API、相等性、编码与路由结果保持不变 | `just test` |
| 质量检查通过 | 全部改动 | 无 lint、格式或类型错误 | `just lint`、`just check`、`git diff --check` |

## 相关文档

- [ADR-0004：通过可选 Alconna 集成从 Ref 派生发送目标](../../adr/0004-derive-alconna-targets-from-refs.md)
- [ADR-0011：以单一 RefContext 注入事件引用上下文](../../adr/0011-use-a-single-ref-context-dependency.md)
- [项目边界与公开契约](../../architecture/overview.md)
- [平台支持矩阵](../../architecture/platform-support.md)
