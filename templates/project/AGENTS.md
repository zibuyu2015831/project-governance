# {{project_name}} — AI 开发入口

这是本项目的开发入口。先读本文件，再按 [`dev_docs/README.md`](dev_docs/README.md) 的路由读取约束。项目定位、用户和非目标只写在 `dev_docs/product/`，这里不复述。

## 工作规则

- `dev_docs/` 保存长期约束、产品事实和不可逆决策；`plans/` 只保存实现前方案，完成后删除。
- 新增能力前先读 [`dev_docs/product/non-goals.md`](dev_docs/product/non-goals.md) 和 [`dev_docs/product/future-constraints.md`](dev_docs/product/future-constraints.md)。
- 方案中的事实先回到代码、文档或命令核验，再请求用户确认；未确认的内容是提案，不是约束。
- 能机械判定的规则必须有测试或检查；检查输入缺失时失败，不静默跳过。
- 发现规则与现实冲突时，指出冲突和证据；不要默默执行或默默放宽。
- 结束实现前运行 `python3 scripts/check_governance.py .`（若项目已有脚本，使用项目约定的等价命令）。
- 首次启用本项目的 git 门禁时运行 `git config core.hooksPath .githooks`；门禁逻辑仍应在 CI 中复核。

## 结案前反查

删除方案前逐条回答，有结论的写入对应文档，没有就直接删：

- 这次变更是否产生了新的长期约束或未来约束？
- 是否推翻或修改了已有决策？
- 是否暴露了新的、尚未被自动防住的重复性风险？
- 方案里还有哪些内容没有长期价值、可以直接删除？

详细的文档分类、上限和生命周期见 [`dev_docs/README.md`](dev_docs/README.md)。
