# {{project_name}} — AI 开发入口

这是本项目的开发入口。先读本文件，再按 [`dev_docs/README.md`](dev_docs/README.md) 的路由读取约束。

## 项目定位

- 目的：{{purpose}}
- 解决的问题：{{problem}}
- 目标用户：{{users}}
- 第一项有用结果：{{first_outcome}}

## 边界

以下内容明确不属于当前范围：

{{non_goals}}

## 工作规则

- `dev_docs/` 保存长期约束、产品事实和不可逆决策；`plans/` 只保存实现前方案，完成后删除。
- 方案中的事实先回到代码、文档或命令核验，再请求用户确认；未确认的内容是提案，不是约束。
- 能机械判定的规则必须有测试或检查；检查输入缺失时失败，不静默跳过。
- 发现规则与现实冲突时，指出冲突和证据；不要默默执行或默默放宽。
- 结束实现前运行 `python3 scripts/check_governance.py .`（若项目已有脚本，使用项目约定的等价命令）。
- 首次启用本项目的 git 门禁时运行 `git config core.hooksPath .githooks`；门禁逻辑仍应在 CI 中复核。

详细的文档分类、上限和生命周期见 [`dev_docs/README.md`](dev_docs/README.md)。
