# consolidate-resolve-project-root-helpers Specification

## Purpose
TBD - created by archiving change consolidate-resolve-project-root-helpers. Update Purpose after archive.

## Requirements

### Requirement: contract-file-defines-4-invariants

modifies: consolidate-resolve-project-root-helpers

`_lib/_resolve_project_root_contract.yaml` SHALL define 4 invariants for the project_root resolvers: invariant_env_override (non-empty `RDDF_PROJECT_ROOT` wins); invariant_git_probe (in a git repo ⇒ the canonical project root: main repo root for a main repo or a linked worktree, submodule's own root in a submodule); invariant_cwd_fallback (outside a git repo ⇒ cwd as-is); invariant_function_signature (bash echoes, Python returns `str`).

#### Scenario: contract file exists and is valid YAML

- **WHEN** reading `_lib/_resolve_project_root_contract.yaml`
- **THEN** the file SHALL be well-formed YAML, parseable via `yaml.safe_load`; the file SHALL define all 4 invariants with `id`, `semantics`, `applies_to` keys; the file SHALL reference ADR-0033 for git probe behavior

#### Scenario: contract version field for evolution
- **WHEN** the contract YAML is modified in future
- **THEN** the `schema_version` field SHALL be bumped
- **AND** all 3 implementations + 2 compliance tests SHALL be re-verified

### Requirement: bash-helper-satisfies-contract

modifies: consolidate-resolve-project-root-helpers

`skills/_lib/orchestrator_entry.sh::_resolve_project_root` SHALL satisfy all 4 contract invariants and SHALL resolve the same project root as the Python implementations in every context, including a linked worktree.

#### Scenario: bash helper returns env override
- **WHEN** `RDDF_PROJECT_ROOT=/explicit/path` env var is set
- **AND** bash helper `_resolve_project_root` is invoked
- **THEN** the helper SHALL return `/explicit/path`

#### Scenario: bash helper returns git toplevel

- **WHEN** `RDDF_PROJECT_ROOT` env var is unset and cwd is inside a git repo, including a linked worktree
- **THEN** the helper SHALL return the canonical project root — the main repo root for a main repo AND for a linked worktree, and the submodule's own working tree root inside a submodule (not the raw `git rev-parse --show-toplevel` output)

#### Scenario: bash helper returns cwd as fallback
- **WHEN** `RDDF_PROJECT_ROOT` env var is unset
- **AND** cwd is NOT inside any git repo
- **THEN** the helper SHALL return `$PWD` (cwd as-is)

### Requirement: python-wrapper-satisfies-contract

modifies: consolidate-resolve-project-root-helpers

`skills._lib._python_resolve_project_root.resolve_project_root` SHALL satisfy all 4 contract invariants, behaving identically to the bash helper and the CLI dispatcher, and SHALL return the canonical project root.

#### Scenario: python wrapper returns env override
- **WHEN** `RDDF_PROJECT_ROOT=/explicit/path` env var is set
- **THEN** `skills._lib._python_resolve_project_root.resolve_project_root()` SHALL return `/explicit/path`

#### Scenario: python wrapper returns git toplevel (in git repo)

- **WHEN** `RDDF_PROJECT_ROOT` env var is unset and cwd is inside a git repo
- **THEN** the wrapper SHALL delegate to `_lib.cli.__main__.resolve_project_root()` and return the canonical project root — the main repo root for a main repo AND for a linked worktree, and the submodule's own root inside a submodule

#### Scenario: python wrapper returns cwd fallback (non-git)
- **WHEN** `RDDF_PROJECT_ROOT` env var is unset
- **AND** cwd is NOT inside any git repo
- **THEN** the wrapper SHALL return `os.getcwd()` as-is

### Requirement: python-cli-satisfies-contract

modifies: consolidate-resolve-project-root-helpers

`_lib.cli.__main__.resolve_project_root` (per ADR-0033) SHALL satisfy all 4 contract invariants, with one documented exception: invariant_env_override is NOT supported by default in the CLI layer. Its git probe SHALL return the canonical project root.

#### Scenario: python CLI returns git toplevel

- **WHEN** `RDDF_PROJECT_ROOT` env var is unset and cwd is inside a git repo
- **THEN** `_lib.cli.__main__.resolve_project_root()` SHALL return the canonical project root — the main repo root for a main repo AND for a linked worktree, and the submodule's own root inside a submodule

#### Scenario: python CLI returns cwd fallback
- **WHEN** `RDDF_PROJECT_ROOT` env var is unset
- **AND** cwd is NOT inside any git repo
- **THEN** the CLI resolver SHALL return `os.getcwd()` as-is

### Requirement: upstream-stage-scripts-fail-loud-in-worktree

上游阶段脚本（P0 / P1 / P1.5 / planner entry / planner exit）在 cwd 身份不是项目根且未显式设置 PROJECT_ROOT / RDDF_PROJECT_ROOT 时 SHALL 以 rc=3 拒绝执行，原因二选一：cwd 位于 linked worktree，或 cwd 是主仓的子目录（非根）；stderr SHALL 给出可执行的 canonical 项目根路径与固定原因 token（`linked worktree` / `subdirectory of the project root`）；显式 PROJECT_ROOT / RDDF_PROJECT_ROOT 覆盖优先；本要求不改变任何写点落点，artifact 仍以当前工作树为权威副本

#### Scenario: worktree-cwd-rejected-loudly
- **WHEN** cwd 是 linked worktree 且 PROJECT_ROOT 未设置时运行任一上游阶段脚本
- **THEN** 脚本以 rc=3 退出并在 stderr 打印 main repo 根路径与「请 cd 后重跑」指引，且不写入任何 state 或 artifact 文件

#### Scenario: subdir-of-main-repo-rejected-loudly

- **WHEN** cwd 是主仓的子目录（不是根）且 PROJECT_ROOT 未设置时运行任一上游阶段脚本
- **THEN** 脚本以 rc=3 退出，stderr 含固定 token `subdirectory of the project root` 与 canonical 根路径，且不写入任何 state 或 artifact 文件
