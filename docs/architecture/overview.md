# 项目边界与公开契约

## 先建立一个印象

`nonebot-plugin-uniref` 是一个小型 NoneBot 插件：它把当前 Uninfo 会话中的用户或场景转换为稳定 Ref，并提供
统一字符串 codec，供业务插件把实体作为主键组成或普通数据字段保存。

v0.1 已按架构决定完成本地实现和验证，但包尚未发布。

## v0.1 核心能力与公开接口

| 能力或公开入口 | 对外含义 | 关键边界 | 主要实现位置 |
|---|---|---|---|
| `UserRef(scope, id)` | 引用平台或实例身份空间中的用户 | 不绑定 Bot，不表示资料可查或目标可达 | `src/nonebot_plugin_uniref/refs.py` |
| `SceneRef(scope, type, id)` | 引用该身份空间中的一种场景 | `id` 是完整规范标识；parent、guild 和 path 不单独参与相等性 | `src/nonebot_plugin_uniref/refs.py` |
| `get_user_ref(bot, session)` | 从当前 Bot 与 Uninfo 会话提取用户 Ref | 只接受已验证的 Adapter/scope 组合 | `src/nonebot_plugin_uniref/params.py` |
| `get_scene_ref(bot, session)` | 从当前 Bot 与 Uninfo 会话提取场景 Ref | 来源或场景事实不足以形成完整身份时显式失败 | `src/nonebot_plugin_uniref/params.py` |
| `encode_ref(ref)` | 产生稳定、可持久化的规范字符串 | 编码包含版本与实体种类 | `src/nonebot_plugin_uniref/codec.py` |
| `decode_ref(value)` | 严格恢复 `UserRef` 或 `SceneRef` | 畸形输入、未知种类和不支持版本失败 | `src/nonebot_plugin_uniref/codec.py` |
| `EventUserRef` / `EventSceneRef` | 在事件处理函数中注入相应 Ref | 只是 `Annotated[..., Depends(...)]` 便利入口 | `src/nonebot_plugin_uniref/params.py` |
| `to_target(ref, bot=?)` | 从可发送 Ref 派生 Alconna Target | 可选集成；不查询平台或保证可达性，不支持的目标明确失败 | `src/nonebot_plugin_uniref/alconna.py` |

发行包名是 `nonebot-plugin-uniref`，导入包名是 `nonebot_plugin_uniref`。

## 稳定语义

- `scope` 是 ID 相等域，不只是 Adapter 名称；自托管或多租户平台需要区分实例边界。
- 自动提取的支持单位是已验证的 Adapter/scope 组合；相同 scope 不会让未核对的 Adapter 自动获得支持。
- 两个 Ref 只有所有字段相等时才相等；它们可作为字典键或业务联合主键的组成。
- Bot 不默认进入 User/Scene Ref。插件若需要按 Bot 隔离业务数据，应在自己的业务键中显式加入 Bot 维度。
- `SceneRef.id` 是完整、规范且可持久化的场景标识，未必逐字等于 `session.scene.id`。
- Scene 拓扑是可变资料，不默认进入 `SceneRef`；若原始 ID 只在父级内唯一，提取层必须组合完整 ID 或拒绝。
- codec 负责跨存储复用；数据库布局、索引和业务 record ID 由消费者决定。
- Ref 存在不等于 Uninfo 资料当前存在、Member 已确认、实体可重新查询或当前可达；只有已验证且可发送的
  Ref 能转换为 Target。

当前 codec 使用 `uniref:v1:<kind>:...` 格式，各组件按 UTF-8 做规范百分号编码。解码器会拒绝同值的非规范
写法，从而保证同一个 Ref 只有一个字符串键。

## 数据流与依赖方向

```text
Adapter event
     |
     v
Uninfo Session (统一运行时事实)
            |
            v
UniRef identity extraction
(持久化完整性与平台规则)
            |
            v
      UserRef / SceneRef
        /             \
       v               v
encode_ref / decode_ref   to_target (optional)
       |                       |
       v                       v
  业务插件存储          Alconna Target + runtime Bot
```

UniRef 依赖 NoneBot 和 Uninfo 提供事件上下文与统一运行时事实；业务插件依赖 UniRef 的 Ref 与 codec。
Uninfo 不替 UniRef 承诺持久化相等性，UniRef 也不重复提取用户资料、成员资料或场景拓扑。UniRef 不反向
拥有业务数据库，也不负责用 Ref 解析当前资料。Alconna 集成可以用显式 Bot 绑定 Target，或者留下 scope 与
Adapter 交给运行时选择，但不拥有 Bot 生命周期或可达性状态。

当前已知的特殊边界是 Telegram topic：Uninfo 提供的 thread ID 只在 parent chat 内唯一，而 v0.1 尚未定义
稳定的复合 ID 格式，因此 `get_scene_ref` 会显式拒绝该形状。这个检查位于私有提取层，以后可以按已验证的
平台语义增量扩展，不扩大 v0.1 公开 API。

v0.1 当前只从 OneBot V11 × QQClient、原生 Telegram 和原生 Discord 自动提取 Ref。完整边界和新增来源的
证据要求见[平台提取支持矩阵](platform-support.md)。直接构造 Ref 与 codec 不受此白名单限制。

## v0.1 明确不负责

- `Subject`、`OwnerKey` 或通用业务分区；
- `MemberRef`、`BotRef`、`LoginRef`；
- 共享 Identity Registry、ORM 与 surrogate key；
- JSON repository 或 SQLAlchemy 布局；
- 异步 Route resolver、可达性缓存和消息送达保证；
- 不同平台账号自动合并为同一个人。

暂不提供这些内容不会影响 Ref 的比较与持久化；实际代价是消费者仍需表达自己的业务维度、表结构和运行时
查询或发送流程。

## 最重要的质量目标

- **相等性可靠：** 在已承诺的兼容范围内不因换 Bot 或连接错误拆分实体，也不让未验证来源静默生成可能
  碰撞的持久化键。
- **编码稳定：** round-trip、规范输出、版本和严格失败行为由测试保护。
- **后端中立：** 同一 Ref 可以进入 JSON、SQL、Redis、消息队列或内存结构。
- **公开面最小：** v0.1 不提前承诺尚未由真实消费者验证的归属、Registry 或路由抽象。

## 关键决定与待落实细节

- [ADR-0001：v0.1 采用最小实体 Ref 协议](../adr/0001-adopt-minimal-entity-ref-protocol.md)
- [ADR-0002：由 UniRef 从 Uninfo 事实生成持久化身份](../adr/0002-generate-persistent-identity-from-uninfo-facts.md)
- [ADR-0003：v0.1 只从已验证的 Uninfo 来源提取 Ref](../adr/0003-only-extract-from-verified-uninfo-sources.md)
- [ADR-0004：通过可选 Alconna 集成从 Ref 派生发送目标](../adr/0004-derive-alconna-targets-from-refs.md)
- [平台提取与目标转换支持矩阵](platform-support.md)
- [尚待落实的协议细节](../scratch/open-questions.md)
- [现有设计基线](../scratch/identity-design-baseline.md)
- [来源清单](../scratch/source-inventory.md)
