# ADR-0006：采用无前缀、无版本的稳定 Ref 编码

## 状态

已采纳

## 日期

2026-08-29

## 当时遇到了什么

外层 `uniref:v1` 与 namespace 内部版本都会制造额外协议轴，却不能自动迁移业务数据。默认 encoder 一旦
改变，同一实体仍会在新旧 key 下分裂；品牌前缀也不提供 Ref kind 或字段数量之外的新信息。

## 最后决定

`encode_ref()` 只产生一种长期 grammar：

```text
user:<percent-encoded namespace>:<percent-encoded id>
scene:<percent-encoded namespace>:<percent-encoded type>:<percent-encoded id>
```

`user` 与 `scene` 是解码所需的实体 kind。每个组件使用 strict UTF-8 和唯一的规范百分号编码；解码器拒绝
未知 kind、错误字段数、空组件、无效 UTF-8 和非规范编码。

不保留 `uniref` 前缀、codec 版本或 namespace 内层版本。`uniref:v1:*` 已随 0.2.0 发布，但 0.3.0 作为
breaking release 直接切换到上述唯一 grammar：默认 decoder 不兼容旧值，项目也不提供迁移入口。自 0.3.0
起，若确实需要再次破坏既有 grammar，必须重新明确兼容或迁移边界，不能让默认 encoder 静默改写持久化
key。

上游 Adapter/scope token 与 UniRef 输出 namespace 分开映射；上游 token 改变时先拒绝，完成重新审计后
再显式更新映射。

## 为什么这样选

- 持久化兼容的真实边界是 grammar 与 namespace 语义，而不是 key 中的版本号。
- 单一规范编码避免多 decoder、默认版本选择和同一 Ref 的字符串别名。
- Ref kind 足以自描述字段结构；业务应使用明确归 UniRef 所有的字段，而不是靠品牌前缀识别数据来源。

## 带来的影响

- 编码短且唯一，namespace 只由外层 codec 编码一次。
- 0.2.0 的旧字符串不会被 0.3.0 自动读取；本次明确接受该 breaking cutover，不在代码中保留 legacy 路径。
- 普通升级不得改变既有 token、字段顺序或规范编码；新增能力应使用新的 namespace 或实体 kind。
- `decode_ref()` 成功不构成数据来源认证，调用方仍需在业务 schema 中明确字段所有权。

## 落实与确认

- 实现位置：`src/nonebot_plugin_uniref/codec.py` 与 `refs.py`。
- 自动化验证：固定 golden vectors、严格解码、旧前缀拒绝、特殊字符规范编码和 round-trip。

## 替代与扩展关系

- 部分替代 [ADR-0001](0001-adopt-minimal-entity-ref-protocol.md) 中“编码必须携带版本”的要求；kind、规范
  编码与严格失败语义保持不变。
- namespace 与完整规范 ID 的当前边界由
  [ADR-0010](0010-use-stable-namespaces-and-complete-entity-ids.md)定义。
