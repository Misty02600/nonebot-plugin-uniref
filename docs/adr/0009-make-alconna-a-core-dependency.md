# ADR-0009：将 Alconna 设为核心依赖

## 状态

已采纳

## 日期

2026-08-29

## 当时遇到了什么

`to_target()` 已是顶层公开能力和 README 基础用法，但 Alconna 仍被设计成可选 extra。默认安装因而可能
成功导入 Ref，却在调用核心示例时缺少依赖；代码还需要为这种半安装状态保留惰性导入和额外错误分支。

## 最后决定

- `nonebot-plugin-alconna>=0.62.1,<0.63.0` 作为主项目依赖，不再提供 `alconna` extra。
- 默认安装后，顶层 `to_target()` 必然具备运行时依赖；代码使用正常导入，不保留缺依赖降级路径。
- QQ、飞书、Milky 等具体 Adapter 仍是已验证平台的测试依赖，不随主包全部安装。
- Ref 是持久化身份、Target 是运行时路由的职责划分不变；`TargetUnavailableError` 只表示当前 Ref 或 Bot
  无法形成受支持目标。

## 为什么这样选

- 默认安装应覆盖 README 展示的全部核心 API。
- 删除 extra、惰性导出和运行期依赖探测后，安装契约与错误语义更直接。
- 当前代码规模不值得为 Target 桥接拆分新的发行包。

## 带来的影响

- `pip install nonebot-plugin-uniref` 会传递安装 Alconna。
- `to_target()` 的平台支持、Bot 校验、selector 与可达性边界不变。

## 落实与确认

- 项目元数据：`pyproject.toml`。
- 公开导入与 Target 构造：`src/nonebot_plugin_uniref/__init__.py`、`alconna.py`。
- 首版发布前公开入口更名为 `ref_to_target()`；Alconna 作为核心依赖的决定不变。
- 默认安装、测试和类型检查使用同一依赖边界。

## 替代关系

- 部分替代 [ADR-0004](0004-derive-alconna-targets-from-refs.md) 中可选 extra、惰性导入和缺依赖错误的决定；
  Ref→Target 的确定性派生语义继续有效。
