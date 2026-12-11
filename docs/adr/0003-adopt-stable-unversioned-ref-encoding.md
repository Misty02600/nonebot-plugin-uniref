# ADR-0003：采用无前缀、无版本的稳定 Ref 编码

状态：已采纳 | 日期：2026-08-29

## 背景与卡点

早期原型在编码前加了 `uniref:v1:` 前缀。实际使用中，品牌前缀不提供实体 kind 与字段数之外的新信息，而外层数字版本号也无法自动迁移业务数据库——只要默认 encoder 改写输出，同一实体在新旧 key 下依然分裂，反而多出一套多版本 decoder 和兼容分支负担。

## 决定

`UserRef` / `SceneRef` 的 `.encode()` 与 `.decode()` 采用无品牌前缀、无数字版本号的唯一规范 grammar：

```text
user:<percent-encoded namespace>:<percent-encoded id>
scene:<percent-encoded namespace>:<percent-encoded type>:<percent-encoded id>
```

`user` / `scene` 为未编码实体 kind，其余组件按 strict UTF-8 做唯一规范百分号编码；`UserRef.decode()` 与 `SceneRef.decode()` 严格拒绝不匹配或未知 kind、字段数不符、空组件、无效 UTF-8 和同值的非规范编码，确保同一 Ref 只有一个规范字符串键。

## 放弃的方案

- **保留 `uniref:v1:` 前缀与版本号**：增加存储长度与协议轴，却不能解决 namespace 或 ID 语义变更引起的相等性迁移问题。
- **宽松解码多种等价编码（如未转义或小写 hex）**：会破坏字符串层面直接比较和数据库唯一索引的确定性。

## 代价与约束

- 普通版本升级不得改写既有 kind 的 grammar 或已生成 namespace；新增能力只能通过新 namespace 或新 kind 扩展，真正的格式破坏必须作为 breaking release 显式处理。
- `UserRef.decode()` / `SceneRef.decode()` 成功仅表示语法规范，不代表数据来源认证，调用方仍需在自身 schema 中明确字段归属。
- 关键落地位置：`src/nonebot_plugin_uniref/refs.py`
