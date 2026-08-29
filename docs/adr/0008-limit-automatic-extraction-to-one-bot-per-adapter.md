# ADR-0008：自动提取只承诺每个 Adapter 单 Bot

## 状态

已采纳

## 日期

2026-08-29

## 当时遇到了什么

Uninfo 0.11.1 的 Session cache key 不包含 Bot 或应用 ID。同一进程内两个相同 Adapter 的 Bot 若产生相同
session ID，后一个事件可能取得前一个 Bot 的 Session。为每个平台修复这种缓存污染，需要同时审计缓存键、
原始事件与多 Bot 组合，会显著扩大自动提取契约。

## 最后决定

1. UniRef 自动提取只承诺一个 NoneBot 进程内每个 Adapter 最多一个 Bot。
2. `bot.self_id` 与 `session.self_id` 不一致时允许直接失败；UniRef 不承诺从原始 Event 修复其他 Bot 留下的
   Session。
3. 这个部署边界不改变持久化相等性。App-local ID 仍必须把 AppID 等必要 authority 写入 namespace，因为
   不同进程或汇总后的数据库仍会同时保存多个应用的 Ref。
4. 将来若要支持同 Adapter 多 Bot，需要重新审计 Uninfo cache、平台事件字段和失败语义，不能把某个平台的
   局部恢复逻辑推广成通用保证。

## 为什么这样选

- 它把运行时部署前提与持久化身份安全分开。
- 自动提取可以保持明确的 fail-closed 校验，不需要为尚未承诺的部署形态增加缓存恢复抽象。
- 新平台仍可使用原始 Event 证明 ID family；这不等于承诺同 Adapter 多 Bot。

## 带来的影响

- 支持矩阵和新增平台测试不要求覆盖同进程、同 Adapter 多 Bot。
- 同 Adapter 多 Bot 的偶然成功不属于兼容契约。
- 直接构造 Ref、codec 和跨进程保存不受该运行时限制。

## 落实与确认

- 自动提取统一严格校验 Bot 与 Session 的 `self_id`。
- 平台测试覆盖受支持单 Bot 形态以及不匹配时的拒绝路径。

## 相关决定

- [ADR-0003：只从已验证的 Uninfo 来源提取 Ref](0003-only-extract-from-verified-uninfo-sources.md)
- [ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md)
