# 架构决定

这里只保留持续约束公开契约、持久化相等性或部署边界的当前决定。Adapter 的具体字段映射与支持范围放在
[平台支持矩阵](../architecture/platform-support.md)，不为每次平台接入或内部 namespace 排列调整单独建立 ADR。

- [ADR-0001：采用最小实体 Ref 协议](0001-adopt-minimal-entity-ref-protocol.md) — 值对象与后端中立边界
- [ADR-0002：由 Uninfo 事实生成持久化身份](0002-generate-persistent-identity-from-uninfo-facts.md) — 运行时事实与持久化身份的职责
- [ADR-0003：只从已验证的 Uninfo 来源提取 Ref](0003-only-extract-from-verified-uninfo-sources.md) — fail-closed 来源策略
- [ADR-0004：从 Ref 派生 Alconna Target](0004-derive-alconna-targets-from-refs.md) — 身份与运行时路由的边界
- [ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md) — User/Scene 独立解析与 namespace 组成原则
- [ADR-0006：采用无前缀、无版本的稳定 Ref 编码](0006-adopt-stable-unversioned-ref-encoding.md) — 持久化 wire grammar
- [ADR-0007：用 RefContext 承载上下文限定的 ID 构造](0007-bind-id-construction-to-ref-context.md) — operator、At 等已知 ID 的统一入口
- [ADR-0008：自动提取只承诺每个 Adapter 单 Bot](0008-limit-automatic-extraction-to-one-bot-per-adapter.md) — 运行时部署前提
- [ADR-0009：将 Alconna 设为核心依赖](0009-make-alconna-a-core-dependency.md) — 默认安装契约；部分替代 ADR-0004 的可选依赖条款
- [ADR-0010：以稳定 namespace 配合完整规范 ID](0010-use-stable-namespaces-and-complete-entity-ids.md) — authority/family 与复合 ID 的字段边界
- [ADR-0011：以单一 RefContext 注入事件引用上下文](0011-use-a-single-ref-context-dependency.md) — 当前 Ref 属性、显式 ID 构造与失败时机

Uninfo fork 与旧原型只作为调查来源；没有被当前 ADR 或 architecture 明确采纳的部分，不构成 UniRef 契约。
