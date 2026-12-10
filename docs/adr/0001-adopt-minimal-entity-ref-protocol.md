# ADR-0001：采用最小实体 Ref 协议

状态：已采纳 | 日期：2026-08-16

## 背景与卡点

跨平台插件持久化身份时，容易把三件不同生命周期的事揉进同一个模型：平台实体的稳定身份、业务数据的归属分区（如“群内用户”或“按 Bot 隔离”），以及当前通过哪个在线 Bot 发送消息。一旦混在一起，换 Bot、移动频道或新增业务维度都会破坏已有主键，强绑定共享数据库/ORM 又会让独立插件无法直接复用。

## 决定

UniRef 只定义两个不可变值对象 `UserRef(namespace, id)` 与 `SceneRef(namespace, type, id)` 作为持久化实体协议，不依赖任何数据库或共享 Registry。事件提取通过单一 `RefContext`（及等价的 `get_*_ref` 函数）注入；主动发送由作为核心依赖的 Alconna 桥接 `ref_to_target()` 从 Ref 临时派生 `Target`，路由信息不反向进入 Ref 字段或相等性。

## 放弃的方案

- **以 `Subject` / `OwnerKey` 作为核心对象**：只能勉强覆盖 global/user/scene/user-in-scene 四种分区，无法自然表达转发规则的源/目标、双用户关系或带角色的普通字段；组合键应由消费者用两个 Ref 自行表达。
- **把 Bot、Adapter 或递归 `parent` 树写入 Ref**：Bot 是观察与操作上下文，parent 多数时候是可变拓扑；把它们塞进身份会在换号或频道换分类时错误拆裂实体。
- **以共享 ORM Registry 整数 ID 作为跨插件协议**：本地自增 ID 强依赖单库生命周期，跨库无法外键关联，重建迁移即失效。
- **直接持久化 Alconna `Target`**：`Target` 包含在线状态、宽松 `verify()` 与不参与序列化的 selector，服务运行时路由而非稳定身份。

## 代价与约束

- 业务插件仍需自行定义联合主键、表结构、Bot 隔离维度与消息发送失败处理。
- `Target` 必须每次从持久化 Ref 重新构造；`ref_to_target()` 只恢复地址与 selector，不保证 Bot 在线、在群或有权限。
- 关键落地位置：`src/nonebot_plugin_uniref/refs.py`、`params.py`、`alconna.py`
