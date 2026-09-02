# 项目文档

当前事实放在 `architecture/`，长期架构决定放在 `adr/`。本地临时调查可留在被忽略的
`docs/scratch/`，共享文档不依赖其中内容。

| 想了解什么 | 看哪里 |
|---|---|
| 项目边界、核心 API 与职责 | [架构概览](architecture/overview.md) |
| Adapter、namespace、事件提取与 Target 支持 | [平台支持矩阵](architecture/platform-support.md) |
| 为什么 Uninfo `scene_path` 不能直接作为持久化 SceneRef | [场景身份边界](architecture/scene-path-and-durable-identity.md) |
| 当前仍约束设计的正式决定 | [ADR 索引](adr/README.md) |
| 后续可能从 Ref 查询当前 Uninfo 资料 | [PLAN-0003](plans/todo/0003-query-uninfo-entities-from-refs.md) |
