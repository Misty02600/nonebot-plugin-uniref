# ADR-0002：只从已验证的 Uninfo 来源提取 Ref

状态：已采纳 | 日期：2026-08-17

## 背景与卡点

`nonebot-plugin-uninfo` 的 `SupportScope` 和 `Session.scene_path` 面向运行时兼容分类与会话分桶，不是持久化身份协议：未知 Satori 平台会统一折叠成 `"Satori"`，同一个 `scope` 经原生 Adapter、Satori 或 OneBot V12 接入未必具有兼容 ID；`scene_path` 则丢弃实体种类与 `SceneType`、用不转义的 `_` 拼接（`"a_b"+"c"` 与 `"a"+"b_c"` 碰撞）且无法反推发送目标。若自动提取盲目兜底，会在数据库中悄悄写入碰撞且不可迁移的脏键。

## 决定

UniRef 信任 Uninfo 提供的运行时 `Session` 事实，不自建第二套事件提取器；自动提取严格采用 fail-closed 白名单，只接受已在平台支持矩阵完成字段与相等域审计的 `(adapter, scope)` 组合，并分别判定 User 与 Scene 支持状态。仅在 Uninfo 丢失 ID family / authority provenance 时，由已审计平台规则读取当前原始 Event 做交叉验证。未验证来源或不支持的事件、场景与 Bot 配置形状抛出 `RefUnavailableError`（`RefContext` 注入阶段转为 `SkippedException` 跳过 Handler）；`Bot`、`Session` 与 `Event` 事实互相矛盾时抛出 `ValueError`（`RefContext` 不跳过，直接向外抛出）。

## 放弃的方案

- **直接透传所有非占位 `SupportScope`**：会把不同自托管实例或未核对兼容层的裸 ID 永久合并，事后缺少原始信息几乎无法拆分迁移。
- **把 `(session.scope, session.scene_path)` 直接作为 `SceneRef.id`**：丢失私聊/群/用户种类区分、存在下划线拼接碰撞、无稳定 wire 生命周期且无法恢复 `Target`。
- **读取原始 Event 修补所有 Uninfo 提取缺口**：会演变成与 Uninfo 分叉的第二套平台解析器，大幅抬高维护成本。

## 代价与约束

- Uninfo 支持但尚未完成审计的 Adapter（如 Satori、OneBot V12 等）无法自动提取，必须逐个核对事件与 ID 边界后再接入；直接构造 `UserRef`/`SceneRef` 与 codec 不受白名单限制。
- UniRef 会继承 Uninfo 在部分边缘事件上的上游差异或信息丢失（如 Telegram Topic parent 的 `GUILD` 与部分 callback 形状），不暗中改写 `SceneType` 兜底。
- 关键落地位置：`src/nonebot_plugin_uniref/_platforms/context.py`、[平台支持矩阵](../architecture/platform-support.md)
