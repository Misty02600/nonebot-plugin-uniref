# 项目边界与公开契约

## 先建立一个印象

`nonebot-plugin-uniref` 是一个小型 NoneBot 插件：它把当前 Uninfo 会话中的用户或场景转换为稳定 Ref，并提供
统一字符串 codec，供业务插件把实体作为主键组成或普通数据字段保存。

## 核心能力与公开接口

| 能力或公开入口 | 对外含义 | 关键边界 | 主要实现位置 |
|---|---|---|---|
| `UserRef(namespace, id)` | 引用身份命名空间中的用户 | 不绑定运行时 Bot；同一真人在不同 namespace 中可以拥有不同 Ref | `src/nonebot_plugin_uniref/refs.py` |
| `SceneRef(namespace, type, id)` | 引用该命名空间中的一种场景 | `type` 使用 UniRef 自有的 `SceneKind`；`id` 是场景自身的规范 ID；只有确实限定 ID 有效范围的稳定父坐标才进入 namespace | `src/nonebot_plugin_uniref/refs.py` |
| `RefContext` | 注入当前事件的 Ref 上下文，并在相同 family 中构造其他 Ref | 属性提供当前 User、Scene 与直接 parent；`build_user_ref(id)` / `build_scene_ref(id)` 接受局部 ID | `src/nonebot_plugin_uniref/params.py`、`_platforms/context.py` |
| `get_user_ref(bot, session, event=None)` | 提取当前 `session.user` 的 UserRef | 不是 operator/任意角色入口；无法证明稳定身份时抛出 `RefUnavailableError` | `src/nonebot_plugin_uniref/params.py` |
| `get_scene_ref(bot, session, event=None)` | 提取当前 `session.scene` 的 SceneRef | 无法证明稳定身份时抛出 `RefUnavailableError` | `src/nonebot_plugin_uniref/params.py` |
| `get_parent_scene_ref(bot, session, event=None)` | 提取当前 Scene 的直接 parent Ref | 没有 parent 时返回 `None`；不隐式退回当前 Scene | `src/nonebot_plugin_uniref/params.py` |
| `encode_ref(ref)` | 产生稳定、可持久化的规范字符串 | 首字段是实体 kind，其余组件规范百分号编码 | `src/nonebot_plugin_uniref/codec.py` |
| `decode_ref(value)` | 严格恢复 `UserRef` 或 `SceneRef` | 畸形输入、未知 kind 和非规范编码失败 | `src/nonebot_plugin_uniref/codec.py` |
| `ref_to_target(ref, bot=?)` | 从可发送 Ref 派生 Alconna Target | 不查询平台或保证可达性；显式 Bot 严格约束后续选择，不支持的目标抛出 `TargetUnavailableError`（`SerializeFailed` 子类） | `src/nonebot_plugin_uniref/alconna.py` |

发行包名是 `nonebot-plugin-uniref`，导入包名是 `nonebot_plugin_uniref`。

## 采用的字段规则与公开边界

上表中的入口、Ref 字段语义、codec 格式，以及各支持平台实际生成的 namespace/id 值属于公开契约。
`authority`、`ID family` 和局部作用域只用于解释 UniRef 怎样得到这两个字符串，不对应额外的公开类型；
平台 namespace parser 与内部 route 仍是实现细节。

- `namespace` 选择 ID 的产品空间、稳定签发 authority、ID family 与必要的局部作用域；AppID、租户、实例
  或具体 Chat、群、Guild 只有在限定 ID 有效范围时才进入 namespace。同一真人在不同 namespace 中可以
  拥有不同的 `UserRef`。
- `Ref.id` 只保存被引用实体自身的单个规范 ID，不由 UniRef 拼接 parent 或其他实体坐标。同一 Session 的
  User 与 Scene 仍可属于不同 family 和 namespace。
- `SceneRef.type` 是封闭的 `SceneKind`，与 Uninfo 的 `SceneType` 分属持久化模型和运行时事实；提取层显式
  转换两者，codec 只保存 `SceneKind.value` 并拒绝未知种类。
- namespace 的语义与受支持 pattern 是公开契约，但调用方不应拆分、拼接内部组件。它不保证等于 Uninfo
  `SupportScope.value`；QQAPI 等复合 namespace 使用有语义的 ID family 区分规则。
- 各平台的 ID family、authority、namespace pattern 与 Target 能力统一由
  [平台支持矩阵](platform-support.md)维护；overview 只保留跨平台不变量。
- 自动提取先以 Adapter/scope 选择来源规则，再分别判断 User 与 Scene；相同来源不会让两类实体自动同时
  获得支持。
- `RefUnavailableError` 表示已有实体无法从一致上下文形成稳定 Ref。只有 `RefContext` 本身无法建立时，
  依赖注入才跳过当前 Handler；成功注入后的属性、构造方法与 `get_*` 函数保留异常。当前 Scene 明确没有
  parent 是正常可选关系，`parent_scene_ref` 返回 `None`；Bot、Session 与 Event 互相矛盾时继续报错。
- 自动提取的受支持部署形态是单进程内每个 Adapter 最多一个 Bot。同 Adapter 多 Bot 引起的 Uninfo Session
  cache authority 混淆不属于兼容承诺；Bot 与 Session 的 `self_id` 不一致时统一拒绝。
- Ref 构造分成绝对值对象、`RefContext` 和显式 Session 便利函数三层。`UserRef` / `SceneRef` 允许已知全部
  字段的调用方直接构造；`RefContext.user_ref` / `.scene_ref` 提供当前实体，`build_user_ref(id)` /
  `build_scene_ref(id)` 利用绑定上下文选择 namespace，并保持传入的规范 ID；`get_*` 提供非 DI 的等价入口。
- `RefContext` 不接收 `Uninfo.User`、Member、At segment 或任意对象，也不负责发现 operator、mention 等业务
  角色。调用方先按对象来源提取 canonical ID；UniRef 只证明它应进入当前哪个 identity namespace/family。
  裸字符串无法携带 provenance，因此传入 ID 属于该 family 是调用方责任。
- `build_scene_ref(id)` 固定沿用当前 Scene type 与 family；不能借当前群、C2C 或频道上下文跳到另一
  type/family。`parent_scene_ref` 只按直接 parent 自己的 Uninfo type/id 构造 Ref，不纠正上游类型；没有
  parent 时返回 `None`。已知完整 namespace/type/id 的跨上下文目标直接构造 `SceneRef`。
- 两个 Ref 只有所有字段相等时才相等；它们可作为字典键或业务联合主键的组成。
- Bot 不因“当前由它观察到”而默认进入 Ref。只有平台 ID 本身是 App-local 时，稳定 AppID 才作为 identity
  authority 进入 namespace；单纯按 Bot 隔离业务数据仍由消费者显式增加业务维度。
- `SceneRef.id` 是被引用场景自身的规范 ID；parent-local Scene 把必要父坐标编入 namespace。
- `session.scene_path` 是消费者可用于当前部署分桶的会话路径，不是 canonical scene identity；它不直接进入
  `SceneRef` 或 codec，具体边界见[会话路径与可持久化场景身份](scene-path-and-durable-identity.md)。
- Scene 拓扑是可变资料，不默认进入 `SceneRef`；只有区分 parent-local 实体所必需的稳定父坐标进入 namespace，
  无法证明唯一范围或规范编码时拒绝。
- codec 负责跨存储复用；数据库布局、索引和业务 record ID 由消费者决定。
- Ref 存在不等于 Uninfo 资料当前存在、Member 已确认、实体可重新查询或当前可达；只有已验证且可发送的
  Ref 能转换为 Target。

## 字符串编码

当前 codec 使用无前缀、无预置版本号的稳定 grammar：

```text
user:<percent-encoded namespace>:<percent-encoded id>
scene:<percent-encoded namespace>:<percent-encoded type>:<percent-encoded id>
```

`user` / `scene` 是未编码的实体 kind；其余组件按 UTF-8 做规范百分号编码。解码器会拒绝未知 kind、字段数
不符和同值的非规范编码，从而保证同一个 Ref 只有一个字符串键。增加新的实体 kind 或 identity family 不改变
已有 kind 的编码；平台规则也不能仅因实现升级而改写已经生成的 namespace。

## 消费者如何组合 Ref

Ref 只回答“是谁”或“在哪里”。限流器等业务插件还要自行回答“使用哪条规则”和“消耗哪个 bucket”；这些
业务维度不应反向改变实体身份。以限流器的真实需求为基线，组合方式如下：

| 业务需求 | 实体归属 | 场景过滤或策略 | bucket / 存储键由谁决定 |
|---|---|---|---|
| 全局共享额度 | 不使用 Ref | 任意、私聊或公开场景均可单独过滤 | 消费者使用全局键 |
| 用户在同一 namespace 内跨场景共享额度 | `UserRef` | 仅在平台确实复用同一用户 namespace 时成立 | 消费者把 `UserRef` 编入 bucket 键 |
| 同一真人在不同 namespace 中分别计数 | 每个 namespace 各自的 `UserRef` | 例如 App-local、群内成员或显式账号关联前的身份 | Ref 本身自然隔离 |
| 整个场景共享额度 | `SceneRef` | 可继续按 scene type 过滤 | 消费者把 `SceneRef` 编入 bucket 键 |
| 每个场景中的每个用户独立 | `(SceneRef, UserRef)` 联合键 | scene type 仍是过滤条件 | 消费者定义联合键 schema |
| 同一实体按 Bot 隔离 | 原 Ref 不变 | 无 | 消费者显式增加 Bot / deployment 维度 |

因此，私聊/群聊、成功后才计数、算法参数和 bucket 名都属于限流策略，不属于 `UserRef`；“场景中的用户”
目前也只是两个 Ref 的业务组合，不足以要求 UniRef 增加 `MemberRef`。`encode_ref()` 可以编码每个 Ref，
但联合键的标签、顺序、schema 版本和数据库布局仍由消费者负责。

## 数据流与依赖方向

```text
Adapter event
   |       \
   |        +---------------------+
   v                              v
Uninfo Session            audited raw event facts
(统一运行时事实)        (仅上游丢失 provenance 时)
   |                              |
   +--------------+---------------+
                  v
        verified identity context
      (namespace / domain / authority)
          /                 \
         v                   v
current Session IDs                  RefContext
   get_* helpers       properties / build_*_ref(local_id)
          \                 /
           v               v
             UserRef / SceneRef
        /             \
       v               v
encode_ref / decode_ref        ref_to_target
       |                       |
       v                       v
  业务插件存储          Alconna Target + runtime Bot
```

UniRef 依赖 NoneBot、Uninfo 和 Alconna；前两者提供事件上下文与统一运行时事实，Alconna 承载运行时发送目标。
业务插件依赖 UniRef 的 Ref 与 codec。
通常由 Session 提供事实；当 Uninfo 丢失 ID family/authority 时，经过精确审计的来源规则可以读取当前原始
Event，并用 Session shape 交叉验证。调用方可以把 operator、mention、配置或其他对象解析成规范 ID 后复用
同一上下文限定层；UniRef 不因此重复提取用户资料、成员资料、消息段或场景拓扑。所有来源都
要求 Bot 与 Session 的 `self_id` 相等，不从跨 authority cache 命中中恢复。这个限制也不缩窄持久化身份域：
App-local ID 的 AppID 仍进入 namespace，
以保证不同实例或数据库汇总后的 Ref 不碰撞。Uninfo 不替 UniRef 承诺持久化相等性，UniRef 也不反向
拥有业务数据库，也不负责用 Ref 解析当前资料。Alconna 集成可以用显式 Bot 绑定 Target，或者留下 Target
scope 交给运行时选择；当 identity namespace 已证明是 App-local 时，也会从 Ref 恢复
必须使用的 AppID。它仍不拥有 Bot 生命周期或可达性状态。
显式 Bot 通过已验证 Adapter/产品与 `self_id` 约束 Target；同账号重连实例可以执行，其他账号不能回退。

实现上，`params.py` 只保留单一 `RefContext` DI 与显式 Session 便利入口；`_platforms/context.py` 负责通用来源
校验、Scene type 映射和平台策略编排。需要读取原始事件、区分 ID family 或校验 App/tenant authority 的
复杂平台放入同目录的 `<platform>.py`。它们通过私有 identity policy 或窄的 Scene identity resolver 提供
规则；`_RefContext` 只保存当前来源对应的一份规则。Ref→Target 则先解析为统一的私有 route，再由
`alconna.py` 构造 Target；平台 resolver
使用静态列表，不提供 Provider、Protocol、动态 Registry 或第三方注册 API。

这里按持久化身份平台而不是 NoneBot Adapter 分文件：OneBot V11 与 Milky 可以共同产生 `QQClient` Ref，
而一个通用 Adapter 也可能承载多个不相等的平台身份。Adapter 只作为来源规则中的验证维度；只有引入新的
局部 ID 约束、复杂 authority 或不能由静态表表达的 Target 语义时，才增加平台模块；简单的一一映射继续
留在静态表中。

Telegram topic 是当前 parent-local Scene 规则：当 Uninfo Session 把它表示为
`CHANNEL_TEXT / message_thread_id` 并提供直接 parent chat 时，私有平台规则生成
`namespace="Telegram:<chat_id>"` 与 `id="<message_thread_id>"`。Telegram 规则只解释 Session 已经提供的
Scene 事实，不从 raw Event 修正 type、ID 或 parent。`ref_to_target()` 从 namespace 还原
`Target.id=chat_id` 与 `extra.message_thread_id`，并按 chat ID 正负区分私聊与群聊 Topic。

首批来源是 OneBot V11 / Milky × QQClient、原生 Telegram 和原生 Discord；当前另外支持 QQAPI C2C User/Scene、
群成员 User、群 Scene、公开文字子频道 User/Scene，以及国内飞书消息的 User、私聊 Scene 与群 Scene。QQ
剩余形状、Lark 与其他事件仍按实体事实单独拒绝。完整边界和新增来源的证据要求见
[平台提取支持矩阵](platform-support.md)。直接构造 Ref 与 codec 不受提取规则限制。

## 当前明确不负责

- `Subject`、`OwnerKey` 或通用业务分区；
- `MemberRef`、`BotRef`、`LoginRef`；
- 接收 `User`、`Member`、At segment 或任意对象的通用 Ref 转换，以及 operator/mention 角色专用包装；
- 共享 Identity Registry、ORM 与 surrogate key；
- JSON repository 或 SQLAlchemy 布局；
- 异步 Route resolver、可达性缓存和消息送达保证；
- 不同平台账号自动合并为同一个人。

暂不提供这些内容不会影响 Ref 的比较与持久化；实际代价是消费者仍需表达自己的业务维度、表结构和运行时
查询或发送流程。

## 最重要的质量目标

- **相等性可靠：** 在已承诺的兼容范围内不因换 Bot 或连接错误拆分实体，也不让未验证来源静默生成可能
  碰撞的持久化键。
- **编码稳定：** round-trip、规范输出、kind/字段边界和严格失败行为由测试保护；普通升级不改写已有编码。
- **后端中立：** 同一 Ref 可以进入 JSON、SQL、Redis、消息队列或内存结构。
- **公开面最小：** 当前不提前承诺尚未由真实消费者验证的归属、Registry 或路由抽象。

## 关键决定

- [ADR-0001：采用最小实体 Ref 协议](../adr/0001-adopt-minimal-entity-ref-protocol.md)
- [ADR-0002：由 Uninfo 事实生成持久化身份](../adr/0002-generate-persistent-identity-from-uninfo-facts.md)
- [ADR-0003：只从已验证的 Uninfo 来源提取 Ref](../adr/0003-only-extract-from-verified-uninfo-sources.md)
- [ADR-0004：从 Ref 派生 Alconna Target](../adr/0004-derive-alconna-targets-from-refs.md)
- [ADR-0005：以 namespace 表达按实体解析的最小相等域](../adr/0005-use-minimal-per-entity-identity-namespaces.md)
- [ADR-0006：采用无前缀、无版本的稳定 Ref 编码](../adr/0006-adopt-stable-unversioned-ref-encoding.md)
- [ADR-0007：用 RefContext 承载上下文限定的 ID 构造](../adr/0007-bind-id-construction-to-ref-context.md)
- [ADR-0008：自动提取只承诺每个 Adapter 单 Bot](../adr/0008-limit-automatic-extraction-to-one-bot-per-adapter.md)
- [ADR-0009：将 Alconna 设为核心依赖](../adr/0009-make-alconna-a-core-dependency.md)
- [ADR-0012：以 namespace 表达局部 ID 的有效范围](../adr/0012-put-local-id-scope-in-namespace.md)
- [ADR-0011：以单一 RefContext 注入事件引用上下文](../adr/0011-use-a-single-ref-context-dependency.md)

平台字段、namespace 取值与 Target 支持以[平台支持矩阵](platform-support.md)为准；Uninfo path 与持久化
Scene identity 的关系见[场景身份边界](scene-path-and-durable-identity.md)。
