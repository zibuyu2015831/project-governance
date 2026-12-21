# Project Governance skill 与 plugin

## 目标

把 WhatsNext 已验证的文档治理经验提炼为可迁移的 Claude Code 扩展，完成两个阶段：

1. 用一个 skill 引导新项目完成需求、产品定位和治理选项的逐步确认。
2. 用一个 plugin 打包 skill、模板、生成器、检查器和审查 agent，使确认后的项目能生成 `AGENTS.md`、`dev_docs/`、`plans/` 和 `.githooks/`。

## 边界

- 通用内核只处理文档生命周期、事实核验、规则确认、方案结案和机器检查。
- What's Next 的五模式、证据模型、隐私信任域和产品术语不进入通用模板；它们只能作为未来可选模块。
- 生成前的内容属于草稿；只有用户明确确认后，才写入项目的约束层。
- GitHub Issue、看板、CI 和分支策略作为适配项，不写死在内核。

## 产物

- `skills/new-project/SKILL.md`：发现和确认项目，写草稿并调用生成器。
- `skills/governance-check/SKILL.md`：运行治理检查并解释失败原因。
- `skills/governance-review/SKILL.md`：按独立视角审查项目规则和方案。
- `agents/governance-reviewer.md`：供 Claude Code 隔离审查使用。
- `scripts/bootstrap_project.py`：从确认后的 JSON brief 生成项目治理层，拒绝覆盖已有文件。
- `scripts/check_governance.py`：检查必需文件、文档上限、活动方案数和禁止的归档目录。
- `templates/project/`：最小通用模板。
- `tests/`：生成器、检查器和安全边界的回归测试。

## 实现取舍

- 使用 Python 标准库，避免给治理工具引入运行时依赖。
- 用 JSON brief 作为机器输入，用生成后的 Markdown 作为用户可读的长期文档。
- 默认生成最小目录；没有用户确认的产品或架构事实不填入约束层。
- 检查器是独立命令，skill 只是交互入口；这样即使换成 Codex、CI 或手工调用，机器检查仍然可用。

## 完成判据

- 在干净临时项目中运行生成器，产生完整的治理目录。
- 重复运行不会覆盖现有文件。
- 缺文件、超限、超过 3 个活动方案、出现 `archive/` 或 `plans/done/` 时检查失败。
- 两个 skill 能明确区分“尚未确认的草稿”和“已经可以生成的 brief”。
- 所有测试通过，且 plugin manifest 与 skill 目录符合 Claude Code 约定。

## 与最初设想的差异

- 初始设想是“skill 或 plugin”二选一；实现采用 skill 作为交互入口、plugin 作为可分发容器，二者同时成立。
- 初始设想强调生成 `dev_docs/`；实现额外生成独立检查器和 hook 模板，因为只有目录没有执行面，治理规则仍会依赖记忆。
- 未生成 GitHub Issue 或看板配置；这些属于项目适配器，强行写入会把当前仓库习惯传播到其他项目。
