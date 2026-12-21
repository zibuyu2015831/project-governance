# 决策

每条不可逆决策写清：问题、决定、理由、放弃的替代方案、影响、推翻条件、验证方式。实现细节和过程留在 PR 与 git 历史。

## 生成器和检查器只用 Python 标准库

- 问题：治理工具要在任意新仓库、CI 和不同 AI 工具里运行。
- 决定：`scripts/` 只依赖 Python 3 标准库。
- 理由：治理工具本身不应给目标项目引入运行时依赖或安装步骤。
- 放弃的替代方案：用模板引擎或 YAML 解析库，渲染和配置会更方便，但需要安装依赖。
- 影响：模板渲染用单次正则替换，配置用 JSON。
- 推翻条件：出现标准库无法合理完成、且多个真实项目都需要的能力。
- 验证方式：`tests/test_governance.py` 的 `test_scripts_import_only_the_standard_library` 检查 `scripts/` 的 import。

## JSON brief 是唯一生成输入，并且必须经过确认

- 问题：AI 在发现阶段的推测容易被直接写成项目约束。
- 决定：生成器只读取用户确认后的 JSON brief，缺少 `--confirmed` 时拒绝运行；生成结果是给人读的 Markdown。
- 理由：把“草稿”和“已确认约束”的边界落在一个可检查的输入上。
- 放弃的替代方案：由 skill 直接逐个写 Markdown，草稿和约束会混在同一批文件里。
- 影响：所有字段在写任何文件之前校验；未知值显示为“待确认”。
- 推翻条件：出现比 JSON brief 更易确认、同样可校验的输入形式。
- 验证方式：`test_generation_requires_confirmation_and_does_not_overwrite` 和 `test_generation_rejects_invalid_values_before_writing`。

## 检查器独立于 skill，并复制进生成的项目

- 问题：只有文档目录、没有执行面的规则最终依赖模型记忆。
- 决定：skill 只是交互入口，plugin 是分发容器；检查器是独立命令，生成时复制到目标项目的 `scripts/`，并生成 git hook 调用它。
- 理由：换成 Codex、CI 或手工调用时，机器检查仍然可用。
- 放弃的替代方案：只提供 skill，由模型按说明自行检查。
- 影响：已生成项目持有自己那份检查器，插件升级不会改变它们的检查结果。
- 推翻条件：出现所有目标环境都能可靠调用的共享检查入口。
- 验证方式：`test_bootstrap_generates_and_check_passes`。

## 第一天只生成基础档，其余文档登记路由、按需创建

- 问题：预先生成的空文档会诱导 AI 去填满它，把推测写成约束。
- 决定：生成器只生成基础档；`future-constraints.md` 仅在 brief 列出未来约束时生成；其余文档只在 `dev_docs/README.md` 的路由表登记归处和写法，有第一条确认内容时才创建。检查器只强制基础档，按需文件存在时同样受上限约束。
- 理由：文档的作用是给每类事实一个固定归处，路由表已经提供归处，文件不必预先存在。
- 放弃的替代方案：按项目复杂度分档生成；第一天的复杂度只能靠猜，且档位没有真实用户。
- 影响：新增一类文档时，在模板路由表加一行，而不是加一个空模板。
- 推翻条件：第二个真实项目同时需要两项以上按需能力时，考虑把它们打包成一个档位。
- 验证方式：`test_generates_only_the_baseline_on_day_one`、`test_routing_table_covers_on_demand_documents` 和 `test_checker_requires_plans_and_executable_pre_push`。

## 本地草稿目录 `.scratch/` 自带忽略规则

- 问题：brief 草稿和维护者本地研究不能进入仓库。
- 决定：生成 `.scratch/.gitignore`，内容为 `*` 和 `!.gitignore`；不写根目录 `.gitignore`。
- 理由：目标仓库已有根 `.gitignore` 时，生成器按“不覆盖”规则会跳过它，草稿就不再被忽略；而只写 `*` 会把规则文件本身也忽略掉，克隆后失效。
- 放弃的替代方案：向根 `.gitignore` 追加一行，这会修改用户已有的文件。
- 影响：检查器要求 `.scratch/.gitignore` 存在并包含这两行。
- 推翻条件：无；这是 git 按目录读取忽略规则的直接结果。
- 验证方式：`test_scratch_is_ignored_in_existing_repository`、`test_scratch_ignore_rule_survives_clone` 和 `test_checker_requires_scratch_ignore_rules`。

## 结构化提交信息是可选模块，只要求 WHAT、WHY、VERIFY

- 问题：提交信息承载一次改动的权衡和验证，但并非每个项目都需要统一格式。
- 决定：brief 的 `commit_format` 必须由用户选择 `none` 或 `structured`，不设默认值；选 `structured` 时生成 `commit-msg` hook，只要求非空的 `WHAT:`、`WHY:`、`VERIFY:` 行；豁免范围见 `dev_docs/README.md` 的“提交信息”，判断依据是 git 状态文件和 `fixup!`、`squash!` 前缀，而不是标题里的普通文字。
- 理由：这三项是审查和回溯最依赖的信息，HOW 和 IMPACT 可以从 diff 读出；豁免的提交信息由 git 生成或沿用原提交，不由作者撰写。
- 放弃的替代方案：要求 WHAT/WHY/HOW/IMPACT/VERIFY 全部五项，项目自己的格式可以更宽，但 hook 只强制共同的最小集。
- 影响：`.governance.json` 记录 `commit_format`，检查器据此要求 `.githooks/commit-msg` 存在且可执行。
- 推翻条件：真实项目证明某个豁免被滥用，或最小集不足以支撑审查。
- 验证方式：`test_structured_commit_hook_enforces_required_fields`、`test_structured_commit_exemptions_follow_git_state`、`test_structured_commit_exempts_conflicted_cherry_pick`、`test_checker_requires_scratch_ignore_and_configured_commit_hook`、`test_checker_requires_executable_commit_hook`。
