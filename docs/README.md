# 项目文档

UniRef 的 v0.1 边界和公开词汇已经确定。稳定决定放在 `adr/`，当前公开边界放在 `architecture/`，尚未落实
或仅作为调查证据的内容留在 `scratch/`。

| 想了解什么 | 看哪里 |
|---|---|
| 仓库当前负责什么、公开哪些入口 | [项目边界与公开契约](architecture/overview.md) |
| 当前哪些 Adapter/scope 可以自动提取 Ref 或转换 Target | [平台提取与目标转换支持矩阵](architecture/platform-support.md) |
| 为什么首版只做 `UserRef` / `SceneRef` | [ADR-0001](adr/0001-adopt-minimal-entity-ref-protocol.md) |
| Uninfo 与 UniRef 如何分工、为什么 SceneRef 不保存 parent | [ADR-0002](adr/0002-generate-persistent-identity-from-uninfo-facts.md) |
| 为什么未验证来源默认失败 | [ADR-0003](adr/0003-only-extract-from-verified-uninfo-sources.md) |
| 为什么 Ref 可以派生 Target，但不承诺可达性 | [ADR-0004](adr/0004-derive-alconna-targets-from-refs.md) |
| 两个旧原型已经探索了什么、彼此哪里不同 | [现有设计基线](scratch/identity-design-baseline.md) |
| 编码、JSON layout、repository、SQL 与 Target 旧原型 | [储存与路由原型](scratch/storage-and-routing-prototypes.md) |
| 实现前还需要落实哪些协议细节 | [尚待落实的协议细节](scratch/open-questions.md) |
| 结论来自哪些本地文档和源码 | [来源清单](scratch/source-inventory.md) |
| 已经正式形成的长期决定 | [ADR 索引](adr/README.md) |

当前没有仓库级实施计划；v0.1 已完成本地实现和验证，尚未发布。
