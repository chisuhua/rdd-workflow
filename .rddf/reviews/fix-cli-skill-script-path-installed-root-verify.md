# 验收报告 — fix-cli-skill-script-path-installed-root

> 实现分支：`openspec/fix-cli-skill-script-path-installed-root`（tip `5b1bab51`）
> worktree：`.rddf/wt/fix-cli-skill-script-path-installed-root`
> 已用轮次：**1**（预算 3）
> 审查记录：metis 1 轮（2026-12-16，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-cli-skill-script-path-installed-root/proposal.md` 的 `## Acceptance` 段 —— **7 条**（AC-1 … AC-7），与 improvement `## Acceptance` 同文本。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（spoke 可用）** | **pass** | 临时 spoke 跑 `RDDF_PROJECT_ROOT=<spoke> <repo>/rddf roadmap list-features` ⇒ 正常输出 rc=0、无 `script not found`/`No such file`/`can't open file`；`test_skill_script_points_resolve_from_package_root` 断言 == `<pkg_root>/skills/<name>/<rel>` 且 `.is_file()`；global-install bats 22/22 ok |
| **AC-2（9 路径点 + AST 守卫）** | **pass** | 7 skill handler + `archive_cmd`（`resolve_lib_script("archive.sh")`）+ `init_cmd._source_root()` 全部接入；`test_no_project_root_skills_path_construction_in_cli` passed；3 条自检（多行报红 / `proj_root` 报红 / guard-allow 放行）passed；`doctor_cmd.py` 包根行 + `migrate_improvements_cmd.py:104` 有 `guard-allow` 标记 |
| **AC-3（tier 顺序）** | **pass** | tier1 pkg → tier2 `<proj>/.opencode/skills/rdd-workflow/skills/<name>` → tier3 `$HOME/.agents/skills/<name>` → tier4 `$RDD_WORKFLOW_SRC/skills/<name>` 各有 1 测试；`$HOME` 未设跳过；all-miss → None；`resolve_skill_dir` / `resolve_lib_script` / env 默认 root 均有测试 |
| **AC-4（init 源/目标 + self-install）** | **pass** | `rddf init <target>` 从临时 spoke 执行成功（目标下含 `_lib` / `package.json` / `rddf.sh` / `skills`）；`test_cmd_init_default_source_root_is_package_root`；`test_cmd_init_self_install_guard`（source==target ⇒ rc=1 + 「自覆盖」提示、不抛不半复制） |
| **AC-5（回归）** | **pass** | `./test.sh --gates` ALL PASSED；相关 pytest 40 passed；提交 `5b1bab51` 过 commit-gate（gates + quick） |
| **AC-6（失败语义 + 文案）** | **pass** | 8 处 `missing_script_error(...)` 统一文案 + `return 3`（含 archive 从 1→3，测试已改）；`init` 错误文案打印 `当前 source root=` |
| **AC-7（e2e 挂载）** | **pass** | `test_global_install_external_project.bats` 新增 case 20–22（`roadmap list-features` / `rdd-hub-bootstrap init --help` / `deps cross-repo --help`）均 ok |

## 3. 全量验证

- `./test.sh --gates`（worktree）⇒ ALL PASSED
- `pytest tests/unit/test_cli_skill_script_resolution.py tests/unit/test_cli_init.py tests/unit/test_cli_archive.py tests/unit/test_builder_cli.py tests/unit/test_deps_cmd.py -q` ⇒ 40 passed
- `bats tests/integration/test_global_install_external_project.bats` ⇒ 22/22 ok
- commit-gate 于 `5b1bab51` 提交时执行 `./test.sh --gates` + `./test.sh --quick` 通过

## 4. 实施期注记

- 解析顺序定案（**包根优先**）：与 `doctor_cmd.py` / `env_bootstrap_cmd.py` / `setup_cmd.py` 现状一致（CLI 用与自身同源的脚本）；回退层为 `<proj>/.opencode/skills/rdd-workflow/skills/<name>` → `$HOME/.agents/skills/<name>` → `$RDD_WORKFLOW_SRC/skills/<name>`。
- `archive_cmd` 解析到包根真实现 `_lib/archive.sh`（非 `skills/_lib` compat shim）；缺失 return 3（原 1），测试同步。
- `init_cmd._source_root()` = `Path(__file__).resolve().parents[2]`（包根）；tests 的 fake-repo 夹具改为 monkeypatch `_source_root`。
- `doctor_cmd.py:35` 与 `migrate_improvements_cmd.py:104` 的 `guard-allow` 标记（前者已是包根正确用法；后者是故意的 target-project 探测）。
- `skills/INSTALL.md` 增双根解析一行。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / skip / mock | 无 |
| 范围外 | doctor/env_bootstrap/setup 不迁 helper；bash `skill_root.sh` 顺序不动；`migrate_improvements_cmd.py:104` 语义不动 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 7/7 AC pass
- 判定文件：`.rddf/state/verifier/.ac-verdict-fix-cli-skill-script-path-installed-root.json`（`codebase_commit = 5b1bab51`）
