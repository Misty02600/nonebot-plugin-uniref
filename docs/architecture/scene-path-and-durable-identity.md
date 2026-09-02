# Uninfo `scene_path` 与可持久化场景身份的边界

## 结论

Uninfo 的 `Session.scene_path` 是面向当前事件的会话分桶键。它适合缓存、限流桶、临时回执和限定部署内的
配置索引，但不构成 UniRef 的可持久化场景身份协议。

`(session.scope, session.scene_path)` 只有在 Adapter、部署、场景类型和存储上下文都已经固定，并且调用方
不需要跨插件交换、反向解析或长期兼容时，才能作为局部 `SceneRef` 替代。不能把这一组合直接写入
`SceneRef.id`，也不能把它作为所有 Uninfo 来源都安全的 canonical key。

## 两类键回答的问题不同

| 形态 | 回答的问题 | 兼容责任 |
|---|---|---|
| `scope + scene_path` | 当前运行环境把这次事件归到哪个会话桶 | 由具体消费者、部署和当前 Uninfo 行为负责 |
| `SceneRef(namespace, type, id)` | 长期数据引用的是哪个场景实体 | 由 UniRef 的来源规则、相等语义和稳定 codec grammar 负责 |

Uninfo 0.11.1 把 `scene_path` 描述为类似 `event.get_session_id()` 的会话路径。它不是 `Scene` 的字段，而是
`Session` 根据当前 `scene`、`user` 和直接 parent 临时计算的字符串：

- 私聊使用 `user.id`，有 parent 时拼接 `parent.id`；
- 群聊只使用 `scene.id`，即使存在 parent 也忽略；
- 其他场景有 parent 时使用 `parent.id + "_" + scene.id`；
- 路径不包含实体种类、`SceneType`、Adapter、platform 或 Bot。

精确实现见 [Uninfo 0.11.1 `Session.scene_path`](https://github.com/RF-Tar-Railt/nonebot-plugin-uninfo/blob/v0.11.1/src/nonebot_plugin_uninfo/model.py)。

## 为什么不能直接替代

### 场景类型和实体种类会丢失

同一 `QQClient` scope 下，私聊用户 `123` 和群 `123` 都可以得到 `scene_path="123"`。用户号与群号属于不同
实体种类，没有不重叠保证；如果 User 与 Scene 共用同一存储，私聊 Scene 还会与同 ID 的 User 得到相同二元组。

UniRef 的 `SceneRef.type` 使用项目自有的 `SceneKind`；它和 codec 中的 `user` / `scene` kind 都是相等性与
解码字段，不是展示资料，也不直接保存 Uninfo `SceneType` 的整数值。

### 下划线拼接不是无碰撞编码

`scene_path` 不转义 ID。以下两个不同场景都会产生 `"a_b_c"`：

```text
parent="a_b", child="c"
parent="a",   child="b_c"
```

即使调用方只把结果当 opaque key、从不反向解析，这两个场景仍会错误共享数据。具体平台当前使用纯数字 ID
不能成为通用持久化协议的字符集保证。

### parent 是否属于身份必须按平台判断

`scene_path` 按通用 Scene 形状机械加入或忽略 parent，无法表达平台的 ID 唯一范围：

- Discord Channel 的 Snowflake 在平台范围内唯一，Guild parent 是拓扑、查询或路由上下文，不应改变身份；
- Telegram topic 的 thread ID 只在 parent chat 内唯一，parent 必须进入完整身份；
- `SceneType.GROUP` 分支始终忽略 parent，不能保护可能存在的 parent-local group ID。

因此，namespace 与 ID 的组合应由经过审计的平台规则生成。parent 只在限定局部 ID 有效范围时进入
namespace；可变拓扑和发送上下文不能为了复用 `scene_path` 而进入所有 Scene 的相等性。

### `SupportScope` 不是完整 identity namespace

Uninfo scope 是运行时兼容分类，不保证包含 AppID、tenant、自托管实例、精确 platform 或 ID family。
例如未知 Satori platform 会收敛为同一个 `Satori` scope；QQAPI scope 又混合频道 ID、C2C OpenID 和群聊
OpenID。两个来源得到相同 `(scope, scene_path)`，并不证明它们属于同一 ID 相等域。

User 与 Scene 的原始 ID 还可能来自不同 authority 或 ID family，同一个 Session 不必共享一个持久化
namespace。
UniRef 必须分别解析其 namespace；无法证明时应拒绝，而不是让粗粒度 scope 静默生成长期键。

### 相同 scope 不自动建立跨 Adapter 兼容

原生 Adapter、Satori 和 OneBot V12 可以产生相同的 Uninfo scope，但它们保留的原始 ID、platform 与实例边界
未必相同。接受一个新来源就等于承诺它与已有 Ref 可以比较；这个承诺必须由明确的来源规则和 fixture 支持，
不能由 scope 名称推出。

### `scene_path` 没有 wire-format 生命周期

`scene_path` 没有公开的稳定 grammar、字段边界、规范转义或严格 decoder。Uninfo 改变路径算法时，调用者
也没有一个由该格式所有者负责的兼容或迁移契约。UniRef codec 虽然不把数字版本写入每个值，仍明确固定
User/Scene kind、字段数量和规范编码，并对未知 kind、字段缺失和非规范输入显式失败；不兼容变化必须作为
breaking release 明确兼容与数据处理边界，不能随普通升级静默改写键。

### 会话路径不足以恢复发送目标

主动发送需要知道 private/group/channel 类型，以及 parent 与 child 的结构边界。`"a_b_c"` 无法恢复这些
信息。Ref 到 Target 的转换只能对信息充分且已经验证的形状开放；身份成立但路由上下文不足时仍应失败。

## `scene_path` 仍然适合什么

以下条件同时成立时，消费者可以直接使用 `(scope, scene_path)`，不需要 UniRef：

- key 只在当前部署或当前 Bot 生命周期内使用；
- Adapter、platform 和适用 SceneType 已由业务边界固定；
- User/Scene kind 由表、字段或代码位置隐含；
- 不需要把 key 还原为结构化场景或 Target；
- 不与其他插件交换，不承诺跨 Uninfo 版本读取；
- Bot、App 或实例隔离由消费者自己的业务键明确表达。

这类 key 属于 cache key、bucket key 或 deployment-local configuration key。它们是 `SceneRef` 的消费者侧替代，
不是 UniRef 公共持久化协议的另一种编码。

## 对 UniRef 设计的约束

1. `SceneRef` 必须保留稳定的 Scene type；跨实体存储还必须保留 User/Scene kind。
2. User 与 Scene 的 namespace 分别按产品空间、签发 authority、ID family、必要的 App、tenant、实例与局部
   作用域解析。
3. `SceneRef.id` 是场景自身的单个规范 ID，不直接等于 `scene_path`；parent-local ID 把限定其有效范围所需
   的稳定父坐标编入 namespace。
4. parent、guild、Bot 和 Adapter 只有在决定实体相等性时才能进入 Ref；查询、拓扑和路由上下文保持独立。
5. 未验证来源、未知唯一范围和无法稳定表达局部作用域的场景必须显式拒绝。
6. 现有 kind 的 codec grammar 与已生成 identity namespace 都是稳定契约；新增 kind/family 不能改写旧值，真正
   不兼容的变化必须另行明确兼容、迁移或拒绝边界。
7. `ref_to_target()` 只接受能够从 Ref 无歧义恢复的受支持目标，不能把 `scene_path` 当作可拆分地址。

当前实现已经具备 type、kind、规范 codec、来源验证和安全拒绝。QQAPI 群成员与频道用户分别把群/Guild
坐标放入 namespace，`Ref.id` 仍是局部用户自身的 ID；群与频道 Scene 使用各自原始 ID。公开文字子频道
只把 Guild parent 用于事件交叉验证。Telegram topic 使用
`SceneRef(namespace="Telegram:<chat_id>", type=channel_text, id="<thread_id>")`；负数 chat ID 表示群 Topic，
正数表示私聊 Topic。自动提取只使用 Uninfo
Session 已经表达为 `CHANNEL_TEXT + parent` 的事实，不从 raw Event 补齐缺失字段。其他来源
仍需按各自 ID authority 增加规则，不能直接复用 Telegram 的组件约束或 grammar。详见
[平台支持矩阵](platform-support.md)。

## 相关决定

- [ADR-0001：v0.1 采用最小实体 Ref 协议](../adr/0001-adopt-minimal-entity-ref-protocol.md)
- [ADR-0002：由 UniRef 从 Uninfo 事实生成持久化身份](../adr/0002-generate-persistent-identity-from-uninfo-facts.md)
- [ADR-0003：v0.1 只从已验证的 Uninfo 来源提取 Ref](../adr/0003-only-extract-from-verified-uninfo-sources.md)
- [ADR-0005：以 namespace 表达按实体解析的最小相等域](../adr/0005-use-minimal-per-entity-identity-namespaces.md)
- [ADR-0012：以 namespace 表达局部 ID 的有效范围](../adr/0012-put-local-id-scope-in-namespace.md)
- [ADR-0006：采用无前缀、无版本的稳定 Ref 编码](../adr/0006-adopt-stable-unversioned-ref-encoding.md)
