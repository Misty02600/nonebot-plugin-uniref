# PLAN-0002：从事件上下文生成父场景 Ref

| 状态 | 优先级 | 最后更新 |
|---|---|---|
| 讨论中 | 中 | 2026-08-31 |

## 背景

频道类业务经常需要把数据保存到所属 Guild，而不是当前 Channel。例如 Discord 频道消息的
`session.scene` 是文字频道，直接使用 `EventSceneRef` 会让同一 Guild 下不同频道的数据彼此隔离；业务真正
需要的键可能是 `SceneRef("Discord", SceneKind.GUILD, guild_id)`。

业务不应为 Discord、QQ 频道等来源分别读取 `session.scene.parent`，再自行拼接 namespace、Scene type 和
ID。这会把 UniRef 已经集中维护的平台身份规则重新泄露给每个业务插件，也容易把仅表示拓扑或路由上下文的
parent 错认成稳定实体身份。

## 当前设计与缺陷

### 相关实现与当前行为

- `src/nonebot_plugin_uniref/params.py::get_scene_ref` 与 `EventSceneRef` 固定表示当前
  `session.scene`。
- `src/nonebot_plugin_uniref/_platforms/context.py::_RefContext.scene` 只接受字符串 ID，并沿用当前 Scene 的
  namespace 与 type；把 `guild_id` 传给频道上下文会错误地产生 `CHANNEL_TEXT` Ref。
- `tests/platforms/test_discord_uninfo.py::test_discord_channel_ref_does_not_depend_on_guild_parent` 已确认 Discord
  频道 Ref 使用 Channel Snowflake，Guild parent 不进入该频道的相等性。
- ADR-0002 明确 parent 是否属于身份必须按平台判断；ADR-0007 则明确现有 `RefContext.scene(id)` 不能跨当前
  Scene type/family。

### 缺陷机制、证据与影响

当业务需要父 Guild 键时，现有便利入口只能得到当前 Channel Ref；`RefContext.scene(parent.id)` 又会保留
Channel type。调用方因此只能直接构造 `SceneRef`，并为每个平台重复判断 parent type、namespace 和身份范围。
这是源码与现有测试可以确认的公开能力缺口。

直接把任意 Uninfo parent 映射为同 type 的 Ref 同样不安全：Discord 频道的 parent 是稳定 Guild 实体，而
Telegram Topic 的 parent 虽被 Uninfo 表示为 `GUILD`，实际身份是所属 Chat。QQAPI Guild 等其他 parent
是否开放也必须服从各自已验证的 namespace 与支持边界。

不受影响的是当前场景提取：`EventSceneRef` / `get_scene_ref()` 继续表示当前 Scene；业务直接构造完整
`SceneRef` 的底层能力也继续保留。

## 技术路线

### 目标行为与约束

- 业务可以通过一个跨平台入口请求当前上下文中的父实体 Ref，不再自行写 namespace 分支。
- `EventSceneRef`、`get_scene_ref()` 与 `RefContext.scene(id)` 的既有语义保持不变。
- parent 只在平台规则能证明它代表稳定实体时才能生成 Ref；未知、信息不足或仅用于拓扑/路由的形状继续
  fail closed。
- 不能把 Uninfo 的 `SceneType.GUILD` 机械转换成 `SceneKind.GUILD`；转换必须解释该 parent 在具体平台中的
  真实实体含义。
- 不增加 Discord、Guild、频道等需求专用的 DI 类型或平台专用公开函数。
- 公开 API 形状、直接父级与容器语义的范围，以及首批支持的平台组合均留待 D-001 确认。

### 初步实施步骤

| 顺序 | 改动 | 主要实现位置或符号 | 关键约束 | 预期结果 |
|---:|---|---|---|---|
| 1 | 盘点当前已验证来源的 parent 形状与身份含义 | `docs/architecture/platform-support.md`、各 `_platforms/*.py` | 区分稳定实体、parent-local 身份组件和纯拓扑 | 得到可支持与必须拒绝的最小矩阵 |
| 2 | 建立私有的 parent Scene 解析路径 | `_platforms/context.py::_RefContext` 与必要的平台 resolver | 复用现有来源、namespace、ID 校验和 fail-closed 规则 | 业务不再自行拼 namespace |
| 3 | 按 D-001 选择最小公开入口 | `params.py`、包顶层导出与 README | 不增加按平台或业务角色增长的 API | Discord 等已验证来源可统一取得父实体 Ref |
| 4 | 同步平台边界与验证 | `tests/test_context.py`、`tests/platforms/test_discord_uninfo.py`、架构文档 | 当前 Scene、Telegram Topic 与未验证 parent 不退化 | 新能力与既有语义可独立验证 |

## 待确认事项

### D-001 · P1 需要讨论：父场景能力采用哪一种最小公开语义

- 影响范围：`RefContext` 的稳定公开 API、调用方是否还需注入 Session、可表达的是直接 parent、任意显式
  Uninfo Scene，还是业务意义上的容器场景。
- 候选方向：

  1. `refs.parent_scene()`：由已绑定 Session 取得直接 parent，调用最简单，但只表达一层关系；
  2. 让现有 `refs.scene(...)` 接受 `str | Uninfo.Scene`，或增加等价的通用 Scene 转换入口：能力更底层，但
     调用方仍需取得 parent Scene，且重载语义需要保持清楚；
  3. 提供 `container_scene()` 一类业务层语义：频道取 Guild、Topic 取 Chat、普通群取自己，最贴近数据隔离
     需求，但会引入跨平台“容器”的新概念，范围最大。
- 初步倾向：优先比较方向 1 与方向 2；在更多业务确实需要统一容器层级前，不先引入方向 3。
- 仍需同时确认：首批只开放已明确的 Discord Channel → Guild，还是一并定义 Telegram Topic、QQAPI Channel
  等已支持来源的父实体结果。
- 确认结果：待确认。

## 完成标准与验证

| 验收项 | 覆盖条件或输入 | 预期结果 | 验证方式 |
|---|---|---|---|
| Discord 父 Guild | GuildMessage Session，当前 Scene 为 Channel 且 parent 为 Guild | 通过最终选定入口得到 `SceneKind.GUILD / guild_id`，业务不写 namespace 分支 | 扩展 `tests/platforms/test_discord_uninfo.py` |
| 当前 Scene 兼容 | 同一 Discord Channel Session 调用 `EventSceneRef`、`get_scene_ref()` 和 `refs.scene(channel_id)` | 继续得到原 Channel Ref | 现有测试保持通过并补充针对性断言 |
| 平台语义隔离 | Telegram Topic 的 `CHANNEL_TEXT + parent Chat` Session | 不把 parent 错误生成 Telegram Guild Ref；按确认后的平台规则返回 Chat Ref 或明确拒绝 | 扩展 Telegram 平台测试 |
| 缺失或未验证 parent | 无 parent，或 parent 身份范围尚未验证 | 按确认后的公开失败语义明确失败，不猜测 namespace/type | `tests/test_context.py` 参数化测试 |
| 持久化能力 | 成功生成的父 SceneRef 编码、解码与比较 | 与直接构造的同一稳定 Ref 一致 | codec/refs 现有测试与新增平台用例 |
| 全量质量 | 全部改动 | Ruff、basedpyright、pytest 与 diff 检查通过 | `just lint`、`just check`、`just test`、`git diff --check` |

## 相关文档

- [ADR-0002：由 Uninfo 事实生成持久化身份](../../adr/0002-generate-persistent-identity-from-uninfo-facts.md)
- [ADR-0007：用 RefContext 承载上下文限定的 ID 构造](../../adr/0007-bind-id-construction-to-ref-context.md)
- [平台支持矩阵](../../architecture/platform-support.md)
- [会话路径与可持久化场景身份](../../architecture/scene-path-and-durable-identity.md)
