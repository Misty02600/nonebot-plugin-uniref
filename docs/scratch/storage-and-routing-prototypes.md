# 储存与路由原型

> 当前 `Ref -> Alconna Target` 决定与实现已经由
> [ADR-0004](../adr/0004-derive-alconna-targets-from-refs.md)接管。本页的 Target 内容只保留旧原型证据，
> 不再代表当前公开契约。

## Ref 编码原型

registry 原型已经实现：

- `dump_ref(ref)`：输出带 `version=1` 和 `kind` 的 dict；
- `load_ref(data)`：按版本与 kind 恢复 Ref；
- `ref_key(ref)`：生成经过 URL segment 转义的 canonical string；
- 场景类型落盘为 `private`、`group`、`guild`、`channel_text` 等稳定名称，不直接保存 `IntEnum` 整数。

这个方向解决了业务插件重复拼 key 的问题，但格式绑定了 registry 原型的字段名和嵌套 MemberRef。它是很有
价值的可运行证据，不能直接当作 identity v1 协议发布。

## JSON layout 原型

| Layout | Ref 怎样映射到位置 | 适用场景 | 已知代价 |
|---|---|---|---|
| `FlatJsonLayout` | 所有 Ref 放在一个 JSON，`ref_key` 作 key | 数据量很小的插件 | 文件和锁竞争集中 |
| `DirectSceneJsonLayout` | 按 scope、scene type、parent、scene 分目录 | 群配置、频道配置、成员桶 | 路径结构成为兼容与迁移问题 |
| `DirectMemberFileLayout` | 每个成员单独文件或目录 | 单成员 payload 较大 | 小文件数量多 |

原型的推荐路径是：

```text
<root>/<scope>/<scene_type>/<parent_id?>/<scene_id>/<store>.json
```

其中 UserRef 使用 scope 级桶，SceneRef 使用整文件，MemberRef 在场景文件内使用 `user_id` 作 key。这个布局
表明 Ref 可以决定 path、bucket key 或数据库列，不要求所有后端采用同一种物理主键。

## Repository 与 payload codec

`JsonRepository` 原型提供 `get/set/update/delete/exists/location`，由 layout 决定位置，由
`MsgspecCodec` 或 `RawJsonCodec` 处理业务 payload。它只承诺同步 JSON、同进程文件锁和原子替换，不承诺：

- 异步 I/O；
- 跨进程锁；
- 数据库事务；
- 高频计数器性能；
- 缓存或自动懒加载。

来源文档记录的历史验证为 37 个测试通过，覆盖 Ref round-trip、key、路径转义、三种 layout、repository
读改写和 codec；本仓库没有复制代码，也没有重新运行这些测试。

## 关系型数据库可选形态

旧原型尚未实现数据库后端，但现有讨论已经暴露出三种合理形态：

| 形态 | 优点 | 代价 |
|---|---|---|
| 展开复合列 | 可直接查询、建立部分索引和约束 | 每张业务表重复列与迁移 |
| 单列 canonical Ref | 后端接口统一、表结构简单 | 原生字段查询和外键能力弱，key 可能较长 |
| 插件内 identity 表 + FK | 同一插件数据库内去重，业务表只存 surrogate ID | 需要 join、唯一约束和实体生命周期 |

不建议默认建立所有社区插件共享的全局 identity 表。那会让互不相关插件共同承担 schema 版本、迁移、删除、
隐私和数据库连接的所有权问题。

数据库集成还必须专门处理：

- `parent_id=None` 在复合唯一约束中的后端差异；
- ID 与 canonical key 的长度和索引限制；
- enum 名称与整数值的长期稳定性；
- JSON 字段的跨数据库查询差异；
- 旧字段形状和新协议之间的数据迁移。

## Target 桥接原型

registry 原型的当前映射是：

| Ref | Target 行为 |
|---|---|
| UserRef | 私聊该用户 |
| SceneRef | 发送到该场景，保留 parent 与 channel/private 标志 |
| MemberRef | 默认委托 UserRef，即私聊该用户 |

Uninfo fork 则不让 `MemberRef` 直接转换成 Target，要求调用方显式选择 `user_ref` 或 `scene_ref`。后者能避免
“给成员发私聊”与“发到成员所在场景”之间的隐式选择，但仍没有解决 Bot 可达性。

当 Target 只有 scope、没有 `self_id/adapter/platform` 时，`Target.select()` 只能从当前在线 Bot 中寻找平台
类型匹配的候选。它不保证候选 Bot 在目标群、拥有频道权限或是上次处理事件的 Bot。因此：

- Identity 不应默认绑定 Bot；
- `Ref -> Target` 最多是弱路由条件；
- 稳定主动发送需要额外 Route、可达性缓存或调用方显式提供 Bot；
- 路由信息是否持久化、失效和回退，不应悄悄进入身份相等语义。

## Resolver 与 Member 查询

Uninfo fork 用 Ref 作为主动查询 locator，并探索把完整 channel、parent 和 user 上下文传到 Adapter。来源调查
确认多数 Guild 平台返回父级成员资料，但少数平台包含频道级昵称或权限，因此通用层不能提前把所有
`CHANNEL_*` 压缩成 Guild。

仍未解决的问题包括：

- Resolver 返回的是精确场景资料，还是尽力可用的父级资料；
- 回退后的资料怎样标记真实作用域；
- 缓存按请求场景还是结果作用域分区；
- 私聊 Member 来自父级场景时如何重查；
- 合法 Ref 无法解析时是否只返回 `None`，还是返回带原因的结果。

这些问题属于 Resolver 和运行时资料契约，不应反向决定 Identity 的持久化布局。
