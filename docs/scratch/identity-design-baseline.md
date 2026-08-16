# 现有设计基线

## 这次在看什么

两个旧原型都尝试回答“业务数据属于哪个用户、场景或场景中的用户”，但一个把 Ref 放进 Uninfo 运行时模型，
另一个围绕 Ref 实现编码、JSON layout 和 repository。这里先把共同事实与冲突整理出来，不选最终 API。

## 已确认的共同认识

- `User`、`Scene`、`Member` 包含名称、角色、禁言、加入时间等可能变化或缺失的运行时资料，不适合作为稳定
  身份本身。
- 用户身份、场景身份和“某场景中的某用户”是三个不同业务维度。
- 私聊场景仍是 `SceneRef`，不应因为其 ID 经常等于用户 ID 就自动等同于 `UserRef`。
- 场景用户坐标可以存在，而 `Member` 资料仍然是 `None`；Ref 不能证明 membership 或资料可查询。
- Ref 应是可比较、可哈希、不持有 Bot、Session、Target 或连接状态的纯值。
- `scope` 当前用于表达平台身份域，`adapter`、`self_id` 和 `platform` 更接近运行时接入或路由信息。
- “跨平台”目前表示不同平台使用同一种身份模型，不表示自动识别不同平台账号背后的同一个人。

## 两个原型的模型并不相同

| 概念 | Uninfo fork | registry 原型 | 冲突 |
|---|---|---|---|
| 用户 | `UserRef(scope, id)` | `UserRef(scope, user_id)` | 字段名不同 |
| 场景 | `SceneRef(scope, id, type, parent_id)` | `SceneRef(scope, scene_type, scene_id, parent_id)` | 字段名不同 |
| 场景用户 | 扁平 `MemberRef(scope, scene_id, scene_type, user_id, scene_parent_id)` | 嵌套 `MemberRef(scene: SceneRef, user: UserRef)` | 公开形状和落盘形状不同 |
| 类型约束 | `scope` 使用 Uninfo `SupportScope`，场景使用 `SceneType` | `scope` 归一为字符串，场景复用 Uninfo `SceneType` | 对上游枚举的耦合不同 |
| 编码 | 没有公共版本化 codec | `dump_ref/load_ref/ref_key` v1 | 持久化承诺不同 |
| Target | Uninfo 不直接接受 `MemberRef`，要求选择其 user/scene 语义 | `MemberRef` 默认转成私聊用户 Target | 同一名字有不同发送行为 |

这意味着两个库不能简单同时发布各自的 Ref。即使值表示同一实体，不同类实例也不会相等，调用方还会面对
两套字段、codec 和 Target 行为。新仓库首先需要成为唯一的语义来源，再决定哪些 Adapter 或集成包重用它。

## 旧决定怎样保留

### Uninfo fork 的局部历史

- ADR-0001 曾选择 `SceneUserRef`，理由是名称能直接表达“场景中的用户”，并把身份坐标与 Member 资料分开。
- ADR-0002 后来在 Uninfo fork 中改回 `MemberRef`，主要因为本地储存原型已经使用这个术语，同时允许任意
  场景携带可选 Member 上下文。
- 这些 ADR 同时包含 Uninfo 的事件提取、权限、缓存和解析行为，因此不能整体移植为 identity 项目的决定。

### registry 原型的局部历史

- 选择嵌套 `MemberRef = SceneRef + UserRef`，并要求二者 scope 相同；
- 选择 scope 作为最小身份域，不保存 Bot 路由字段；
- 为 Ref 提供版本化 dict 与 canonical string；
- 把 JSON layout、repository 和 payload codec 放在 Ref 之外；
- 暂缓数据库、RouteRef、异步 repository 和跨进程文件锁。

这些结论已经有原型代码和测试，但仍以特定 JSON 产品形态为前提，也尚未验证 scope 对所有平台都足够。

## 当前暴露出的核心缺口

### Ref 只统一了身份字段，没有自动统一储存

业务表最终仍需采用以下某种方式保存身份：

- 展开 `scope/type/id/parent/user` 复合列；
- 保存一个编码后的 Ref 单列；
- 在插件自己的 identity 表中保存一次，再由业务表引用 surrogate key。

因此 Ref 能消除“每个业务插件重新定义身份语义”，却不能让身份数据本身消失。若项目声称让业务插件免写
持久化样板，就还需要稳定 codec、ORM 类型或 repository 集成。

### 身份、解析和路由目前互相借用

Uninfo fork 使用 Ref 进行主动查询和缓存；registry 原型又把 Ref 转成 `Target`。但合法身份不保证：

- 当前 Bot 能重新查询到资料；
- 任意符合 scope 的 Bot 能到达对应群或频道；
- 成员资料的真实作用域等于 Ref 的场景作用域；
- 事件中的资料快照能在之后恢复。

新设计需要明确 Ref 是身份值，查询和路由是使用 Ref 的独立能力，而不是 Ref 存在时自动成立的保证。

### “适合持久化”意味着长期兼容义务

两个原型已经出现字段名、嵌套方式和 Target 语义差异。如果发布稳定编码，就必须进一步定义版本、枚举编码、
空值规范化、字符转义、未知字段、迁移和相等语义；否则 dataclass 只能算运行时便利对象。

## 暂定的分层词汇

下面只是后续讨论使用的词汇，不是已经采纳的组件或 API：

| 层 | 回答的问题 | 不应顺带承诺什么 |
|---|---|---|
| 运行时语义来源 | 当前事件里看到了哪个用户、场景和可选资料 | 长期身份协议 |
| Identity / Ref | 业务上把谁视为同一用户、场景或场景用户 | 资料存在、Bot 可达、数据库布局 |
| Canonical codec | Ref 怎样稳定落盘和跨版本读取 | 业务 payload 结构 |
| Persistence integration | Ref 怎样进入 JSON、SQL 或其他后端 | 改变 Ref 相等语义 |
| Resolver | 给定 Ref 和明确运行时上下文，怎样尽力查询资料 | 所有合法 Ref 都能解析 |
| Route | 给定身份和在线 Bot 状态，怎样选择发送路径 | 身份与某个 Bot 永久绑定 |

## 哪些内容以后值得正式记录

- 身份相等域和最小字段形成提案后写 ADR；
- canonical codec 的版本与兼容策略形成提案后写 ADR；
- 稳定公开能力落实后更新项目边界；
- JSON、SQLAlchemy 或路由原型只有获得实施规划授权后才进入 plan。
