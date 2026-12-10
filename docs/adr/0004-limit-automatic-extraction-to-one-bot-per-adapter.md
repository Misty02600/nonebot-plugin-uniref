# ADR-0004：自动提取只承诺每个 Adapter 单 Bot

状态：已采纳 | 日期：2026-08-29

## 背景与卡点

`nonebot-plugin-uninfo 0.11.1` 的进程内 Session cache 仅以 `event.get_session_id()` 建键，不包含 Bot 或 AppID。同一进程里若挂载同一 Adapter 的两个 Bot 且产生相同 session ID，后一个事件可能命中前一个 Bot 的缓存 Session。若由 UniRef 替所有平台兜底缓存污染，必须为每个平台重写事件解析与缓存恢复，会彻底破坏最小依赖边界。

## 决定

UniRef 的事件自动提取只承诺“单 NoneBot 进程内每个 Adapter 最多一个 Bot”的部署形态，并统一严格校验 `bot.self_id == session.self_id`，不一致时直接失败，不尝试从原始 Event 恢复跨 Bot 缓存命中。该运行时边界不放宽持久化身份隔离：App-local ID 仍必须把稳定 AppID 写入 `namespace`。

## 放弃的方案

- **在 UniRef 内绕过或修补 Uninfo Session cache**：需要跨所有平台同步维护缓存键与原始事件提取，超出身份引用库职责。
- **既然限制单 Bot，就省略持久化 `namespace` 中的 AppID**：多个独立进程或汇总数据库仍会保存不同应用的数据，去掉 AppID 会导致不可恢复的跨应用 ID 碰撞。

## 代价与约束

- 同进程同 Adapter 多 Bot 下的偶然成功不属于兼容承诺，平台测试也不必覆盖该矩阵。
- 直接构造 Ref、codec 编解码和跨进程汇总存储不受该运行时限制影响。
- 关键落地位置：`src/nonebot_plugin_uniref/_platforms/context.py`
