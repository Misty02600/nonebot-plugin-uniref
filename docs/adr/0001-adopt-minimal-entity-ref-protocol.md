# ADR-0001：v0.1 采用最小实体 Ref 协议

## 状态

已采纳

## 日期

2026-08-16

## 当时遇到了什么

早期方案同时讨论了实体身份、业务数据归属、公共 Registry、ORM 布局和主动发送路由。这样会让 Ref 既像
联合主键，又像数据库记录引用；当业务表把用户或场景当普通字段保存时，插件仍然需要自行决定序列化格式，
而 Bot、parent、Adapter 等运行时信息也可能被误纳入实体相等性。

v0.1 需要先提供一个无需公共数据库也成立的最小协议：业务插件可以比较实体、把它编码成字符串并在之后
恢复，同时可以从当前 Uninfo 会话取得该引用。

## 最后决定

项目和发行包命名为 `nonebot-plugin-uniref`，Python 导入包命名为 `nonebot_plugin_uniref`。

v0.1 只定义两个不可变、带 slots 的值对象：

```python
@dataclass(frozen=True, slots=True)
class UserRef:
    scope: str
    id: str


@dataclass(frozen=True, slots=True)
class SceneRef:
    scope: str
    type: str
    id: str
```

`scope` 表示 ID 所属的平台或实例身份空间。Bot 不默认参与 `UserRef` 或 `SceneRef` 的相等性；如果某个平台
的 ID 只在租户、实例或登录账号内唯一，该边界必须体现在 `scope` 中。提取逻辑无法安全确定 `scope` 时应
显式失败，不能静默折叠到过宽的通用值。

v0.1 的基础函数只有：

```python
def get_user_ref(bot: Bot, session: Uninfo) -> UserRef: ...
def get_scene_ref(bot: Bot, session: Uninfo) -> SceneRef: ...
def encode_ref(ref: UserRef | SceneRef) -> str: ...
def decode_ref(value: str) -> UserRef | SceneRef: ...
```

`get_user_ref` 和 `get_scene_ref` 是普通依赖函数，也允许直接调用。为了让事件处理函数声明所需实体，另外公开
两个依赖注入类型别名：

```python
EventUserRef = Annotated[UserRef, Depends(get_user_ref)]
EventSceneRef = Annotated[SceneRef, Depends(get_scene_ref)]
```

`Event` 只表示值来自当前事件上下文，不进入 Ref 的身份语义。依赖使用普通 `Depends`，不使用会丢弃返回值
的 `parameterless`。

编码是 Ref 持久化协议的一部分，必须具备版本和实体种类信息，并满足：

```python
decode_ref(encode_ref(ref)) == ref
```

同一个 Ref 必须产生唯一、稳定的规范编码；解码器对畸形输入、未知种类和不支持的版本显式失败。具体 wire
grammar、异常类型和首批安全 scope 映射在实现前落实，但不得改变上述公开语义。

## 为什么这样选

- `Ref` 表达“数据里引用哪个平台实体”，即使没有 ORM 或 Registry 也成立；`Key` 留给业务分区键或 codec
  生成的查询键。
- User 与 Scene 分成强类型，能避免万能对象的无效字段组合，并让函数签名直接表达所需实体。
- Bot 是观察、操作或业务隔离维度，不自动改变平台实体是谁。
- 统一 codec 直接消除每个业务插件重复编写序列化代码的问题，同时不强迫它们共享数据库。
- 依赖注入别名只提供 NoneBot 使用便利，不把事件生命周期混入可持久化值。

## 没有采用的方案

- v0.1 不提供 `Subject`、`OwnerKey` 或通用业务分区模型；它们需要由真实消费者另行验证组合语义。
- v0.1 不提供 `MemberRef`、`BotRef`、`LoginRef` 或开放式 `EntityRef` 对象。
- v0.1 不建立共享 Registry、ORM 模型、surrogate ID、JSON repository 或 SQLAlchemy 集成。
- v0.1 不提供 Ref 到 Alconna `Target` 的转换、Bot 选择或主动发送路由。
- `SceneRef` 不包含 parent、guild 或完整 path；拓扑资料不默认参与实体相等性。
- 不把 Uninfo 当前 `SupportScope` 的所有值未经验证地直接承诺为稳定持久化 namespace。

这些能力可以以后以 Ref 的消费者或集成层形式加入，但不能反向改变 v0.1 Ref 的字段含义。

## 带来的影响

- 有利：首版公开面很小；任何存储后端都能复用同一 Ref 与 codec；多 Bot 场景不会制造重复用户身份。
- 代价：业务插件仍需自行决定表结构和业务归属维度；首版也不能只凭 Ref 查询资料或发送消息。
- 风险：`scope` 映射一旦发布即影响持久化数据兼容，因此首批支持范围必须经过跨 Bot、跨 Adapter 和实例边界
  测试，未知情况宁可拒绝。

## 落实与确认

- 实施情况：已落实；源码位于 `src/nonebot_plugin_uniref/`，公开符号由包顶层重导出。
- 自动化验证：`tests/` 共 34 项，覆盖 dataclass equality/hash、codec round-trip、规范编码稳定性、严格
  解码、三个首批 Adapter/scope 来源、未验证来源拒绝、两个 Bot 观察同一 QQ 用户、Telegram topic，以及
  `EventUserRef` / `EventSceneRef` 的依赖声明。
- 质量门：Ruff lint/format、BasedPyright 和 Pytest 全部通过；`uv build` 成功生成 sdist 与 wheel，并在隔离
  环境从 wheel 完成 Ref round-trip；NoneBot 2.5.0 可以加载插件元数据。
- 验证环境：CPython 3.14.2、NoneBot 2.5.0、nonebot-plugin-uninfo 0.11.1，2026-08-16。

## 相关文档

- [ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md)替代了本文公开 Ref
  字段名 `scope`；最小值对象、相等性与后端中立原则保持有效。
- [ADR-0006：采用无前缀、无版本的稳定 Ref 编码](0006-adopt-stable-unversioned-ref-encoding.md)部分替代了
  “编码必须具备版本”和“拒绝不支持版本”的要求；Ref kind、规范编码与严格失败语义保持有效。
- [ADR-0011](0011-use-a-single-ref-context-dependency.md)部分替代了本文公开 `EventUserRef` /
  `EventSceneRef` 的依赖注入方案；普通直接函数与最小值对象原则保持有效。
- [项目边界与公开契约](../architecture/overview.md)
- [ADR-0004：通过可选 Alconna 集成从 Ref 派生发送目标](0004-derive-alconna-targets-from-refs.md)部分替代了
  “v0.1 不提供 Ref 到 Target 转换”的非目标；Ref 数据模型和其余决定保持有效。
