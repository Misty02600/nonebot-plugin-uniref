# Identity 设计理念审查（已收敛）

- 状态：closed；结论已沉淀到 [ADR-0001](../adr/0001-adopt-minimal-entity-ref-protocol.md)
- 审查对象：`E:\Misty\Downloads\nonebot-主键设计建议_20260816_1843.md`
- 交付方式：review inbox
- 执行方式：review only
- Git 基线：仓库尚无首次提交；本次不提交，也不修改实现
- 参照版本：本地 `nonebot-plugin-uninfo 0.11.1`、`nonebot-plugin-alconna 0.62.1`，以及当前 Satori v1 协议文档
- 最终结果：项目命名为 `nonebot-plugin-uniref`；v0.1 只公开 `UserRef`、`SceneRef`、两个提取函数、稳定
  codec，以及 `EventUserRef` / `EventSceneRef` 依赖注入别名。下面保留形成决定时的调查证据，不再作为待回复
  review inbox。

## 结论先行

讨论稿已经正确区分了“实体作为业务键”和“实体作为普通数据引用”，也正确意识到 canonical key 与公共 Registry
是两种不同的落盘方式。现在最大的风险不是缺少某个 ORM 类，而是仍把三种语义压在 Identity 上：

1. 平台实体的稳定身份；
2. 一份业务数据按哪些维度隔离；
3. 当前通过哪个 Bot、Adapter 和在线连接访问或发送。

建议把项目理念收敛为：

> Identity 是平台命名空间内、可移植且可持久化的实体坐标；Bot/Login 是观察与操作上下文；业务归属键和
> 投递地址都是 Identity 的消费者，不反向改变实体相等性。

据此，最小核心只承诺 `UserRef`、`SceneRef`、它们的稳定 codec，以及从 Uninfo 提取这些值的两个函数。
`Subject`、共享 Registry、SQLAlchemy 和 Alconna `Target` 桥接都可以继续原型化，但不应在第一步共同决定
Identity 的字段和相等规则。

这里的“从 Uninfo 提取”不能等同于复制 `session.scope`。当前 `SupportScope` 是服务运行时兼容分类的封闭枚举，
还不是能表达 ID scheme、tenant 和自托管 instance 的持久化身份域。

## 已确认的词汇边界

- `UserRef` / `SceneRef`：可移植的平台实体引用，无需依赖公共数据库，也不保证当前可解析或可达。
- `EntityRef`：强类型 Ref 的 union/type alias，不再建立一套开放字段对象。
- `Key`：留给业务归属或 partition，以及由 codec 产生的 canonical lookup key，不作为实体 Ref 的默认名称。
- `IdentityHandle` / `RegistryId`：某个 Registry 生命周期内的本地数据库句柄，不能代替可移植 Ref。
- `Target` / `Route`：当前怎样选择 Bot 并操作目标，不参与 Ref 的 equality/hash。

仍未固定的是 `BotRef` 与 `LoginRef` 选哪个名称、包含哪些稳定字段，以及上层最终叫 `Subject`、`OwnerKey`
还是 `PartitionKey`。这些名称依赖各自的真实语义，不从本轮的 Ref 决定自动推出。

## 三个参照物分别说明什么

| 参照物 | 它真正解决的问题 | 可借鉴内容 | 不宜直接继承 |
| --- | --- | --- | --- |
| Uninfo ORM | 持久化某个 Bot 观察到的 User、Scene 和 Session 快照，并支持再次查询 | 规范化表、局部 surrogate ID、资料与 ID 分列 | 把 Bot 观察范围当成平台实体身份；把本地整数当成跨插件协议 |
| Alconna `Target` | 描述可发送目标，并按 `self_id`、scope、adapter、platform、selector 选择在线 Bot | Route 所需字段、可达性筛选、主动发送接口 | 用其宽松匹配和可变在线状态定义 Identity 相等性 |
| Satori | 定义跨平台资源、事件和 API 的协议边界 | `platform` 是 ID 命名空间，`adapter` 是通信实现；User、Guild、Channel、Member、Login 分层 | 假设所有平台都天然满足同一种层级或资料完备性 |

## 冗余概念

| 当前讨论中的名称 | 重叠之处 | 建议 |
| --- | --- | --- |
| `UserKey` / `SceneKey` 与 `EntityRef` | 都是“数据中引用哪个实体”的稳定值 | 公开 API 只保留强类型 Ref；`EntityRef` 仅作为 union/type alias |
| `Subject` / `SubjectKey` / `SubjectIdentity` | 混合了业务归属值、规范身份和 Registry 行 | 只保留一个业务层名称，例如 `OwnerKey` 或 `PartitionKey`；数据库行另叫 record/handle |
| `Subject.id` / `Subject.key` / `persist_id` | 把可移植 key 和本地数据库句柄放进同一对象 | Ref/Owner 值只含规范语义；Registry 返回独立的本地 handle |
| `ScopeNamespace` / `BotNamespace` / `IdentityScope` | 混合命名空间的值、业务隔离策略和调用时选项 | 平台身份域、Bot 上下文、业务 partition policy 分别命名 |
| 递归 `SceneKey.parent` 与 `SceneKey.id` | 同时把实体身份和导航拓扑编码进 key | Identity 只含唯一性所需字段；父级、guild、path 放到 SceneContext/关系中 |

## Review items

### R-001 · P0 · 不要把 Bot namespace 设计成第二套 User/Scene Identity

**状态：** 已采纳；Bot 不进入 User/Scene Ref

讨论稿最后倾向于让 `ScopeNamespace` 与 `BotNamespace` 都成为一等身份域，并维护 Bot-scoped 到
Scope-scoped Identity 的映射。这会给同一个平台用户制造多份“身份”，然后再引入映射表把它们重新合并。

具体例子：QQ 用户 `123` 同时被 Bot A 和 Bot B 看到。若积分需要跨 Bot 共享，它属于平台用户
`(qq, user, 123)`；若授权必须按 Bot 隔离，它属于业务坐标 `(Bot A, qq/user/123)`。第二种需求并不表示出现了
一个新的用户，而是数据归属键多了 Bot 维度。

当前 Uninfo ORM 的 `UserModel` 以 `(bot_persist_id, user_id)` 唯一，适合保存 Bot 观察到的资料和执行
`query_user()`；它是 observation/cache identity，不足以证明这就是规范业务身份。Satori 则明确规定
`login.platform` 是 `user.id`、`guild.id` 等 ID 的命名空间，`login.adapter` 只描述通信实现；API 再通过
`platform + login.user.id` 选择发起请求的登录号。

**影响：** 如果继续采用双 Identity，codec、Registry、去重、迁移、查询和账号切换都会同时面对“一实体多
身份”；调用方也难以判断何时需要做映射。若分层，Bot 隔离仍然可以表达，但不会污染实体相等性。

**建议：**

- 规范实体只使用一个由 Provider 给出的 `IdentityDomain`；Satori 可直接使用 platform，Uninfo Adapter 负责把
  `SupportScope` 映射成这个域。
- 单独定义 `BotRef` / `LoginRef` 作为观察、路由或业务 partition 维度。
- 如果某个平台的 ID 确实只在某登录号内有效，Adapter 应产生不同的 opaque domain，而不是让业务调用方临时
  选择 `BOT` 模式。

**怎样验证字段：** 先写相等性不变量，再用录制的 Session/Event fixture 跑矩阵；不是先猜一个字段全集。

| 样例 | Entity Ref 预期 | Bot/Login context 预期 | 验证目的 |
| --- | --- | --- | --- |
| 同一 QQ 用户分别由 Bot A、Bot B 触发 | 两次 `UserRef` 相等 | 两次 Bot/Login context 不等 | Bot 不进入用户身份 |
| 同一 Discord 用户或频道分别经原生 Adapter 与 Satori 接入 | ID 兼容时 Ref 相等 | Route/Adapter 信息不同 | adapter 不自动成为 ID namespace |
| 同一自建平台的公司 A、公司 B 都出现 `user_id=123` | Ref 不等 | 可相同或不同 Adapter | domain 必须包含 tenant/instance 边界 |
| 同一登录号断线重连或进程重启 | Entity Ref 不变 | 稳定 Bot/Login Ref 不变，live Route 可变 | 排除连接序号、对象地址等临时字段 |
| 两个平台恰好有相同 `self_id` | User/Scene 与 Bot/Login Ref 都不等 | Route 各自选择对应平台 | domain 必须阻止跨平台碰撞 |

每个候选字段只通过三个问题决定归属：

1. 字段变化是否意味着平台实体已经不是同一个？如果是，才进入 Entity Ref 或其 domain。
2. 字段变化是否只意味着换了实现、在线连接或发送方式？如果是，只进入 Route。
3. 字段是否用来区分同一实体下不同 Bot 的业务数据？如果是，进入业务 partition，而不是 User/Scene Ref。

当前可先离线验证：为 Uninfo 的 QQ、Discord、Satori Adapter 各保存最小 Session fixture，运行同一组
`extract -> equality -> dump/load` 参数化测试。推荐增强是用两个 Bot 账号和原生/Satori 两条接入各做一次
live smoke test；自建平台实例测试可以等支持对应 Provider 时再做。Satori 的 `login.sn` 已由协议明确为不持久
且可能在连接间变化，因此可以直接排除，不需要实测后才判断。

**需要决定：**

- A（推荐）：一个规范 Entity Identity；Bot 只作为独立上下文或业务维度。
- B：保留 Scope-scoped 与 Bot-scoped 两套 Entity Identity，并承担显式映射及迁移契约。

### R-002 · P0 · 先决定项目是 Identity Protocol，还是通用业务归属框架

**状态：** 已采纳；v0.1 不包含 Subject/Owner

讨论过程中，核心先是 `Subject`，后来又修正为 `UserKey/SceneKey`，最后公共 `Subject` Registry 再次成为主要
交付物。这说明 `Subject` 的产品地位还不稳定。

`Subject(user?, scene?)` 只自然覆盖 global、user、scene、user-in-scene 四种 partition。它无法也不应该表达
转发规则的 source/target、消息的 sender/operator、两个用户之间的关系，或者同一实体在一条记录里的多个
角色。它能做一个很好用的业务归属键，但不是通用实体引用，更不是实体本身。

**影响：** 如果以 `Subject` 为核心，Identity 会被限流、积分、配置等首批消费者的四种 scope 反向塑形；后续
为了支持 Bot、插件实例、命令、租户等维度，容易不断增加 optional 字段或枚举分支。

**两个消费者的检验：**

- “群内积分”确实需要 `(scene, user)` 作为一份数据的 owner，适合验证未来的 `OwnerKey`；
- “转发规则”同时有 source scene、destination entity、发送 Bot/Route 和规则自身 ID。这里的 Ref 是带角色的
  普通字段，不能压成一个 `Subject(user?, scene?)`，也不能由 owner 自动推出投递目标。

这说明 Owner/Partition 是有价值的上层能力，但不是所有 Ref 消费方式的总抽象。

**建议：** v0.1 核心只发布 Ref、codec、Identity Provider 契约和 Uninfo integration。它的独立价值来自严格的
domain 解析、跨 Adapter 相等规则、拒绝不安全 fallback、版本化 codec 和一致性测试，而不只是几个 dataclass。
等至少两个真实的 owner/partition 消费者确认相同组合语义后，再把 `OwnerKey` 作为独立能力加入；若首版必须
加入，应使用可辨别变体并拒绝无效组合，不要让一个全 optional dataclass 同时表示四种类型。

代码组织上可以先在同一仓库内保持 core 与 Uninfo integration 分层；是否再拆成纯 Python distribution 是发布
和复用边界，不必在身份协议尚未稳定时提前增加第二个包。

**需要决定：**

- A（推荐）：Identity-first；Subject/Owner 是可选的上层消费者。
- B：Identity + Subject 同时作为核心，并明确它只支持固定的四种归属模式。
- C：项目主要做通用 PartitionKey，User/Scene 只是内置维度；这会明显扩大产品范围。

### R-003 · P0 · Scene 的父级关系不应默认参与身份相等性

**状态：** 已采纳；parent 不进入 v0.1 SceneRef

讨论稿建议递归 `SceneKey(parent=SceneKey(...))`，以便直接获得 ancestors。这个设计把“频道是谁”和“频道当前
位于哪里”合成了一个值。

当前 Uninfo ORM 的 Scene 唯一约束是 `(bot_persist_id, scene_id, scene_type)`，不含 parent；再次遇到相同 Scene
时会更新 `parent_scene_persist_id`。这说明现有 ORM 实际把 parent 当成可更新资料，而不是身份组成。Satori 的
`Channel.parent_id` 也是可选关系字段，Guild 还是独立资源；平台文档则要求同一 platform 内资源 ID 可兼容。

具体例子：频道 `456` 从分类 `100` 移到 `200`。如果递归 parent 参与 hash/equality 和 canonical key，移动操作会
让所有旧业务引用看起来指向另一个频道；如果 parent 是上下文，身份仍是 `platform/channel/456`，拓扑可以独立
更新。

**影响：** 递归 key 会放大编码长度、比较和索引成本，并把可变层级迁移成主键迁移。反过来，如果某 Provider
的子 ID 只在父级内唯一，完全丢弃父级又会发生碰撞。

**建议：** 默认 `SceneRef(domain, kind, id)`；另用 `SceneContext(scene, parent?, guild?, path?)` 表达导航关系。
只有 Provider 明确证明 ID 是父级局部的，才由该 Provider 把必要的稳定组成编码进 locator/domain；不要因为
想提供 `ancestors()` 就让整棵资料树成为所有平台的 identity。

**需要决定：**

- A（推荐）：identity 与 topology 分离，parent 默认不参与相等性。
- B：parent 是所有 Scene Identity 的必选/可选组成，并接受移动导致 identity 改变。
- C：按 Scene kind/Provider 决定唯一性字段，同时制定清晰的 codec schema 与一致性测试。

### R-004 · P1 · 不要让公共 Registry 的整数 ID 成为社区插件协议

**状态：** 已采纳；v0.1 不提供公共 Registry

共享 `user_identity` / `scene_identity` / `subject` 表能消除同一数据库内的重复列，但 `subject_id = 37` 只在
某个数据库及其生命周期中有意义。跨数据库时不能建立 FK；Registry 被重建、迁移或被不同 NoneBot 实例使用
时，整数的意义也可能变化。

**影响：** 一旦业务插件把本地整数当作稳定身份写进自己的数据库、备份、消息队列或 API，Registry 生命周期
就变成整个生态的隐式单点约束。

**建议：**

- canonical、版本化、可自描述的 Ref/Owner 编码才是跨插件协议；必须能在没有 ORM 时 round-trip。
- Registry 只作为明确共享同一数据库、迁移系统和生命周期的可选部署优化；其返回值叫 local handle，不能写入
  `Subject` 值对象。
- SQLAlchemy 集成可分别提供单列 `TypeDecorator`、可查询 composite columns 或 Registry FK，调用方按需求选。

这个库无法让身份数据凭空消失；它能消除的是“每个插件重新定义字段语义和序列化代码”。

**需要决定：**

- A（推荐）：portable key 是规范协议，Registry 是可选优化。
- B：公共 Registry 是运行 Identity 插件的强制基础设施，并正式承担备份、迁移和恢复契约。

### R-005 · P1 · 强类型 Ref 可以保留，但资源种类和关系要分开

**状态：** 已采纳；v0.1 只保留 UserRef 与 SceneRef

Satori 分开 User、Guild、Channel、GuildMember、Login；Uninfo 则为了业务便利把 Guild、Channel、Group、Private
归为 Scene，并把 Member 表示成 User 在 Scene/Guild 中的资料。两种抽象服务不同层级。

建议公开层继续保留 `UserRef` 与 `SceneRef`，避免业务函数接受过宽的万能 Target；内部 codec 使用稳定的 kind
判别。`EntityRef` 仅作 union alias，不再定义一套自由 `fields` 数据模型。`MemberRef` 若保留，应被定义为
`SceneRef + UserRef` 的关系坐标，它不证明 Member 资料存在，也不是第三种独立平台实体。

Scene kind 可以先覆盖 Uninfo 的业务抽象，但编码应允许未来新增 kind，避免把 Python `IntEnum` 数值直接当成
长期 wire value。

**已确认部分：** 公开实体坐标采用 `UserRef` / `SceneRef`，`EntityRef` 只作 union；Registry 本地整数另用
handle/id 命名。因此下面不再保留“开放式 EntityRef”作为候选方向。

**仍需决定：**

- `MemberRef` 是否进入 identity core，还是只留在 Uninfo integration；
- Scene kind 使用开放字符串还是稳定的独立枚举，以及怎样兼容 Uninfo `SceneType`。

### R-006 · P1 · Alconna Target 只作为 Route 参照，Resolver 名称也要区分方向

**状态：** 已采纳；Route/Target 不进入 v0.1

Alconna 0.62.1 的 `Target` 同时包含目标 ID、parent、private/channel 标志、`self_id`、scope、adapter、platform、
selector 和 extra。`select()` 会优先按 `self_id` 找 Bot，失败后清空它，再用 selector 随机选择符合条件的在线
Bot；`verify()` 对缺失 parent/self_id 采用宽松匹配。这些行为适合路由，不适合稳定 identity。

因此 `Ref -> Target` 不能是无上下文、永远成功的固有转换。更清晰的边界是：

```text
Uninfo Session --extract--> Entity Ref
Entity Ref + Route Policy + online Bots --resolve--> Alconna Target
Entity Ref + Query Context --resolve--> current User/Scene data
```

讨论稿里的 `IdentityResolver.user(session)` 实际是 extractor/adapter；而 Uninfo 当前的 `resolve_ref(ref)` 是反向
查询。两个方向都叫 Resolver 会让接口难以理解。

**建议：** 使用 `from_session()` / `IdentityProvider` 命名 runtime -> Ref；保留 `Resolver` 给 Ref -> runtime data
或 route。Target 桥接放可选 integration，不进入 core equality/codec。

**需要决定：**

- A（推荐）：Identity、data resolver、route resolver 三层分开。
- B：Identity 对象直接携带 Target 所需路由信息，并接受其在线状态和 Adapter 细节进入持久格式。

### R-007 · P0 · 当前 `SupportScope` 不能直接充当可持久化 Identity Domain

**状态：** 已采纳原则；具体首批映射仍待实现核查

网页端讨论最后建议把 Uninfo `scope` 的语义强化为 ID namespace，甚至优先把 Ref 和 scope 语义直接放回
Uninfo。本地实现说明这个方向不能只靠文档改名完成：`SupportScope` 当前是封闭 `StrEnum`，它表达的是 Uninfo
已知的平台兼容分类，不足以表示任意 ID scheme、tenant 或自托管 instance。

`SupportScope.ensure_satori(platform)` 会把所有未识别值统一映射为 `SupportScope.satori_other`，其持久化值只是
`"Satori"`。例如两个独立自托管实例都出现 `user_id=123` 时，直接使用
`UserRef(scope=session.scope, id="123")` 会把它们永久合并。即使不是自托管平台，营销意义上的平台名也不保证
ID scheme 相同：当前映射已经特意把 Satori 的 `red/onebot/...` 归到 `QQClient`，把 `qq/qqguild` 归到
`QQAPI`，说明“都是 QQ”仍可能不能直接比较 ID。

反过来，codec 的 `version=1` 只能说明字节格式，无法修复一个过粗 domain 已经造成的错误相等关系。一旦错误
Ref 被业务数据采用，后续必须知道原始 platform/instance 才能拆分；这些信息若没有落盘，迁移可能不可恢复。

**建议的职责边界：**

- `SupportScope` 继续作为 Uninfo 运行时分类和 Provider 的输入提示；
- `IdentityDomain` 表示一个稳定、opaque 的 ID 相等域，至少能区分 ID authority/scheme 与 tenant/instance；
- `IdentityProvider` 拥有 `Session -> IdentityDomain/Ref` 映射，并对不安全或未知场景显式失败；
- Provider 还要拥有 domain alias、规则变更和数据迁移说明，不能让每个业务插件自行拼接 instance 字符串；
- codec format version 与 domain mapping version 分开管理，不因 Provider 实现升级就让所有 Ref 自动改变相等性。

具体例子：

| 输入 | 当前直接复制 `scope` 的结果 | 目标保证 |
| --- | --- | --- |
| Satori 未识别平台 A、B，各有 user `123` | 都成为 `Satori/123` | Provider 能生成不同 domain，或拒绝持久化 Ref |
| QQ 用户经 OneBot 与 Satori `onebot` 接入 | 都属于 `QQClient`，但尚需 fixture 证明 ID scheme 兼容 | 兼容时 Ref 相等，不兼容时 domain 不同 |
| QQ 开放平台与 QQ 客户端都出现裸 ID `123` | `QQAPI/123` 与 `QQClient/123` | 不因营销平台名相同而合并 |
| 同一自托管实例换 Adapter | 若 Adapter 被拼入 scope 会错误拆分 | domain 稳定，Route/Adapter 可变化 |

**需要决定：**

- A（推荐）：identity 定义独立的 opaque domain 契约；Uninfo integration 的 Provider 负责映射，原始
  `session.scope` 只作输入，未知场景拒绝产生 durable Ref。
- B：先在 Uninfo 上游把 `SupportScope` 改造成开放、instance-aware、带明确 ID compatibility 承诺的协议，再由
  identity 直接复用；这会扩大 Uninfo 的公开兼容与迁移责任。
- C：v0.1 只支持经过白名单验证的现有 scope，并把其他平台标为 experimental/non-durable；它可以作为 A 的
  分阶段落地方式，但不能把 `Satori` / `Unknown` fallback 当稳定 domain。

## 建议的最小原型顺序

1. 先确认 R-007 的 domain 所有权，并用三个真实平台样例验证唯一性：QQ 多 Bot、Discord Guild/Channel、
   一个可自建平台；未知映射必须失败，不能静默落到 `Satori` / `Unknown`。
2. 定义 `UserRef`、`SceneRef` 的 equality/hash 和结构化 v1 codec；不加入 parent tree、Bot 或 persist ID。
3. 从同一个 Uninfo Session 同时产出 Entity Ref 与独立 Bot/Login context，验证两者不会混淆。
4. 用“群内积分”和“转发规则”验证同一 Ref 分别作为业务 key 与普通 value，业务侧不再写序列化代码。
5. 再分别试验 SQLAlchemy 单列、复合列和共享 Registry；它们必须读取同一 canonical value。
6. 最后做 Ref + RoutePolicy -> Alconna Target，并专门测试多 Bot、离线、不可达和歧义选择。

## 最终收敛

公开层不增加 Provider、Registry、Owner 或 Route。`get_user_ref` / `get_scene_ref` 负责从 `Bot + Uninfo`
上下文生成 Ref；无法安全确定平台或实例范围时显式失败。具体首批 scope 映射、codec wire grammar、异常类型
和注入测试转入[尚待落实的协议细节](open-questions.md)，不再扩大 v0.1 公开面。

## 参考

- 本地 Uninfo：`E:\Dev\Projects\MigutBot\nonebot-plugin-uninfo\src\nonebot_plugin_uninfo\orm.py`
- 本地 Alconna：`E:\Dev\Projects\MigutBot\nonebot-plugin-uninfo\.venv\Lib\site-packages\nonebot_plugin_alconna\uniseg\target.py`
- [Satori 总览与资源模型](https://satori.chat/zh-CN/protocol/)
- [Satori 平台与适配器](https://satori.chat/zh-CN/advanced/internal.html)
- [Satori Channel](https://satori.chat/zh-CN/resources/channel.html)
- [Satori GuildMember](https://satori.chat/zh-CN/resources/member.html)
- [Satori Login](https://satori.chat/zh-CN/resources/login.html)
- [Alconna UniSeg 发送对象](https://nonebot.dev/docs/best-practice/alconna/uniseg/utils#%E5%8F%91%E9%80%81%E5%AF%B9%E8%B1%A1)

## 回复格式

可以逐条回复，例如：

```text
R-001 accept A
R-002 discuss：我希望 Subject 首版就服务限流和配置
R-003 accept A
```

没有列出的替代方案也可以直接提出；选项不是穷举。
