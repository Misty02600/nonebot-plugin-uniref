# 来源清单

## 这次整理的范围

整理时间：2026-08-16。

本次只读取并总结原资料，没有删除或改写来源仓库。新仓库中的链接和说明应能独立理解；下面的本地路径用于
继续核查源码和原文，不构成将来发布文档的外部依赖。

## 来源一：nonebot-plugin-uninfo fork

- 本地路径：`E:\Dev\Projects\MigutBot\nonebot-plugin-uninfo`
- Git 分支：`feat/lightweight-reference-models`
- 整理时 HEAD：`659012faca3410f3412d5c7b890b555fc228563c`
- 状态：存在未提交的 README、查询、缓存、ORM、权限和部分 Adapter 修改。

| 来源 | 带来的信息 | 在本仓库中的处理 |
|---|---|---|
| `docs/architecture/overview.md` | Uninfo 运行时模型、Ref、查询、缓存和 ORM 的边界 | 提炼运行时资料与身份的区别 |
| `docs/adr/0001-use-scene-user-ref.md` | 曾用 `SceneUserRef` 表达任意场景用户 | 作为被替代的来源方案保留 |
| `docs/adr/0002-allow-optional-member-context-in-any-scene.md` | Uninfo fork 已采纳通用 `MemberRef` 与可选 Member | 只作为 Uninfo 局部决定，不继承状态 |
| `docs/plans/doing/PLAN-0001-member-ref-resolution.md` | 频道查询、父级回退、缓存作用域和 Adapter 差异 | 提炼到查询与路由问题 |
| `README.md` | 当前 Ref 字段与调用示例 | 用来核对公开语义 |
| `src/nonebot_plugin_uninfo/model.py` | 扁平 Ref dataclass | 与 registry 原型模型比较 |
| `src/nonebot_plugin_uninfo/params.py` | `resolve_ref` 与绑定 Bot 的查询 | 用来识别身份和解析的耦合 |
| `src/nonebot_plugin_uninfo/target.py` | Ref 或运行时模型到 `Target` 的映射 | 用来识别身份和路由的耦合 |
| `src/nonebot_plugin_uninfo/fetch.py` | Ref 作为成员缓存键的探索 | 作为运行时消费者证据 |

## 来源二：nonebot-plugin-uninfo-registry 本地原型

- 本地目录名：`nonebot-plugin-uninfo-store`
- 本地路径：`E:\Dev\Projects\MigutBot\nonebot-plugin-uninfo-store`
- 包与项目名：`nonebot-plugin-uninfo-registry`
- 状态：目录没有 `.git`，因此没有可记录的 commit 基准；内容按 2026-08-16 本地快照整理。

| 来源 | 带来的信息 | 在本仓库中的处理 |
|---|---|---|
| `memory-bank/projectbrief.md`、`productContext.md` | 原型目标、用户与范围 | 提炼问题陈述和边界 |
| `memory-bank/features/ref-core-v0.1.md` | 嵌套 Ref、scope 和编码原则 | 与 Uninfo fork 的扁平模型比较 |
| `memory-bank/features/api-behaviors.md` | 提取、编码、Target 和 repository API | 拆分成候选能力层 |
| `memory-bank/features/json-storage-layout-presets.md` | 三种 JSON layout | 保留为储存原型，不设为默认决定 |
| `memory-bank/systemPatterns.md` | codec、layout、repository 和路由的职责 | 提炼组件边界 |
| `memory-bank/integrations/uninfo-and-target.md` | `Target.select()`、scope、Bot 路由和可达性 | 提炼身份与路由边界 |
| `memory-bank/testing.md`、`progress.md` | 原型记录的测试覆盖和已知缺口 | 作为历史证据，未在本仓库重新运行 |
| `src/nonebot_plugin_uninfo_registry/refs.py` | Ref、`dump_ref`、`load_ref`、`ref_key`、`to_target` | 保存编码和模型形状证据 |
| `layouts.py`、`repository.py`、`json_codecs.py` | JSON 位置、读写和 payload codec | 提炼储存集成原型 |

## 项目级已验证资料

还核对了：

- `E:\Dev\Projects\MigutBot\bot-docs\index.md`
- `E:\Dev\Projects\MigutBot\bot-docs\notes\platforms\nonebot\uninfo-member-query-boundary.md`

其中最后验证于 2026-08-15 的结论是：上游 `nonebot-plugin-uninfo==0.11.1` 已提供当前 Session 和成员查询，
但不提供这里讨论的持久化身份协议；成员资料在任何场景都可能缺失，事件资料也不保证之后能重新查询。

## 额外讨论输入

`E:\Misty\Downloads\nonebot-主键设计建议_20260816_1816.md` 提供了 Identity、强类型 key、复合列与本地
identity 表、版本化编码等建议。它是讨论输入，不是已验证的项目决定。
