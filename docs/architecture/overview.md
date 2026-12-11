# 项目架构总览

`nonebot-plugin-uniref` 是面向 NoneBot2 的轻量库插件：它从 `nonebot-plugin-uninfo` 运行时会话提取可比较、可序列化的 `UserRef` 与 `SceneRef`，提供统一字符串 codec，并支持将可发送的 Ref 转换为 `nonebot-plugin-alconna` 的 `Target`。

系统只负责**持久化实体身份**；业务数据分区、数据库布局、Bot 路由策略、可达性保证与资料查询均归调用方或上游负责。

## 核心结构

```mermaid
flowchart TD
    Event["Adapter Event + Uninfo Session"] --> Context["来源审计与上下文 (RefContext)"]
    Context --> Ref["实体值对象 (UserRef / SceneRef)"]
    Ref -->|"持久化编解码"| Codec["规范 Codec (.encode / .decode)"]
    Ref -->|"派生发送地址"| Target["Alconna Target (ref_to_target)"]
    Codec --> Storage["业务插件存储"]
```

## 核心能力与公开契约

发行包名 `nonebot-plugin-uniref`，导入包名 `nonebot_plugin_uniref`，顶层公开入口如下：

| 公开入口 | 对外语义 | 关键约束与失败行为 | 核心源码位置 |
|---|---|---|---|
| `UserRef(namespace, id)` | 身份命名空间内的用户引用 | 不可变值对象，不绑定运行时 Bot；同一真人在不同 namespace 可有不同 Ref | `src/nonebot_plugin_uniref/refs.py` |
| `SceneRef(namespace, type, id)` | 命名空间内的场景引用 | `type` 为封闭枚举 `SceneKind`；`id` 是场景自身规范 ID，必要局部父坐标放入 `namespace` | `src/nonebot_plugin_uniref/refs.py` |
| `RefContext` | 单一 NoneBot 依赖注入上下文 | 提供 `user_ref` / `scene_ref` / `parent_scene_ref` 与 `build_*_ref(id)`；构造期遇 `RefUnavailableError`（未验证来源或不支持的事件/场景/Bot 配置）转为 `SkippedException` 跳过 Handler，`Bot`/`Session`/`Event` 事实矛盾（`ValueError`）及注入后异常照常抛出 | `src/nonebot_plugin_uniref/params.py` |
| `get_user_ref` / `get_scene_ref` / `get_parent_scene_ref` | 非 DI 的显式 Session 提取函数 | 无法证明稳定身份抛 `RefUnavailableError`，字段无效或 `Bot`/`Session`/`Event` 事实矛盾抛 `ValueError`；无直接 parent 时返回 `None` | `src/nonebot_plugin_uniref/params.py` |
| `UserRef` / `SceneRef` `.encode()` / `.decode()` | 规范字符串编解码 | `user:<ns>:<id>` 与 `scene:<ns>:<type>:<id>`；严格拒绝跨 kind、畸形与非规范百分号编码 | `src/nonebot_plugin_uniref/refs.py` |
| `ref_to_target(ref, bot=?)` | 从可发送 Ref 派生 Alconna `Target` | 不发网络请求、不保证可达；不支持目标抛 `TargetUnavailableError`（`SerializeFailed` 子类） | `src/nonebot_plugin_uniref/alconna.py` |

## 逻辑组件与职责边界

| 逻辑组件 | 职责边界 | 核心源码位置 |
|---|---|---|
| 值模型与规范编解码 | 定义 `UserRef`、`SceneRef`、`SceneKind` 及唯一可逆字符串格式；不做平台白名单校验 | `refs.py` |
| 上下文与平台规则 | 校验 `bot.self_id == session.self_id`、按 `(adapter, scope)` 分派平台策略，并只在 Uninfo 丢失 provenance 时读取已审计的原始 Event；按持久化平台分文件，不提供动态注册表 | `params.py`、`_platforms/` |
| Alconna 路由桥接 | 将受支持的 Ref 解析为私有 `_TargetRoute` 并组装 `Target`，显式 Bot 或 App-local namespace 通过 selector 严格约束候选 Bot | `alconna.py`、`_platforms/` |

## 核心不变量与明确非目标

- **实体身份与业务分区分离**：Ref 只回答“是谁 / 在哪里”；按群、按 `(SceneRef, UserRef)` 联合键或按 Bot 隔离，都由业务插件自行组合。
- **不混入运行时与可变拓扑**：Bot、Adapter、在线连接和普通父子层级不进入 Ref；只有平台证明决定 ID 唯一性的 authority（如 AppID）或局部作用域（如 Telegram Chat ID、QQ 群/Guild）才进入 `namespace`。
- **已知范围外 fail-closed**：未审计来源、不匹配的 Bot/Session、无法发送的容器场景一律显式拒绝，不静默退回粗粒度值。
- **明确不负责**：`Subject` / `OwnerKey`、`MemberRef` / `BotRef`、共享 Identity Registry / ORM、从 `At`/任意对象自动猜测 ID、异步资料查询、消息可达性保证与跨平台账号自动合并。

## 平台矩阵与架构决定

- 平台字段映射、namespace 规则与 Target 边界：[平台提取与目标转换支持](platform-support.md)
- [ADR-0001：采用最小实体 Ref 协议](../adr/0001-adopt-minimal-entity-ref-protocol.md)
- [ADR-0002：只从已验证的 Uninfo 来源提取 Ref](../adr/0002-only-extract-from-verified-uninfo-sources.md)
- [ADR-0003：采用无前缀、无版本的稳定 Ref 编码](../adr/0003-adopt-stable-unversioned-ref-encoding.md)
- [ADR-0004：自动提取只承诺每个 Adapter 单 Bot](../adr/0004-limit-automatic-extraction-to-one-bot-per-adapter.md)
- [ADR-0005：将局部 ID 的有效范围放入 namespace](../adr/0005-put-local-id-scope-in-namespace.md)
