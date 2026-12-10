# ADR-0005：将局部 ID 的有效范围放入 namespace

状态：已采纳 | 日期：2026-09-02

## 背景与卡点

不少平台的实体 ID 并非全局唯一，而是在某个签发方或局部容器内有效（如飞书与 QQAPI 的 AppID、Telegram Topic 的 `message_thread_id` 仅在 `chat_id` 内唯一、QQ 群 `member_openid` 仅在群内唯一、QQ 频道用户仅在 Guild 内唯一）。此前曾尝试保持 `namespace` 静态、把父坐标与实体 ID 拼成复合 `Ref.id`（如 `<chat_id>:<thread_id>`），结果导致 `Ref.id` 与平台/Uninfo 原生 ID 脱节，调用方必须理解私有拼接格式，且 `build_*_ref(id).id != id`。

## 决定

1. `Ref.id` 始终只保存被引用实体自身的单个规范 ID，UniRef 不拼入父坐标或其他实体 ID；`RefContext.build_*_ref(id)` 通过校验后原样保留 `id`。
2. `namespace` 是不透明字符串，统一表达产品空间、签发 authority、ID family，以及使局部 ID 唯一所必需的作用域（外层 codec 整体做一次规范百分号编码）。User 与 Scene 各自独立解析 `namespace`。
3. 仅用于导航或查询的可变拓扑（如 Discord Channel 的 Guild parent）仍不进入 `namespace`。当前局部作用域模式为：
   - Telegram Topic：`namespace=Telegram:<chat_id>`，`id=<message_thread_id>`
   - QQ 群成员：`namespace=QQAPI:<AppID>:group:<group_openid>`，`id=<member_openid>`
   - QQ 频道用户：`namespace=QQAPI:<AppID>:guild:<guild_id>`，`id=<user_id>`

## 放弃的方案

- **静态 `namespace` + 复合 `Ref.id`**：虽然能保证唯一性，但把“实体 ID”和“有效范围”混在同一字段，破坏与 Uninfo `User.id` / `Scene.id` 的一一对应。
- **引入结构化 `Namespace` 对象或公开 `parent` 字段**：增加公开类型与序列化复杂度，且容易诱使调用方把普通拓扑 parent 误写入身份。

## 代价与约束

- 局部 ID 的 `namespace` 会随具体 Chat、群或 Guild 变化，子场景与其直接 `parent_scene_ref` 不一定共享同一 `namespace`。
- `namespace` 内部 parser 保持私有，调用方不应自行拆分或拼接；各平台具体 pattern 以[平台支持矩阵](../architecture/platform-support.md)为准。
- 关键落地位置：`src/nonebot_plugin_uniref/_platforms/context.py`、`telegram.py`、`qqapi.py`
