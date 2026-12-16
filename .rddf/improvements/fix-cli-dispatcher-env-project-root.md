---
优先级: P0
来源: >-
  2026-12-15 HydraForge spoke 只读实测：`RDDF_PROJECT_ROOT=<spoke> rddf guide` 从非
  rdd 项目 cwd（/tmp/opencode/rddfprobe）执行 ⇒ 打印 `not a rdd-workflow project`
  并 exit 0；同 cwd / 同 env 下 `rddf doctor --category improvement-status` 正常
  （doctor 在 `_NO_STATE_CHECK` 白名单内）。
阶段: phase-4
分类: core-impl
类型: fix
主题: "rdd CLI dispatcher 的 RDDF_PROJECT_ROOT 优先级与单次解析"
roadmap_ref:
  project_id: "多方对称 + 回归 (P1-P3, 后续)"
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-16 归档） · 原记录：已批准（2026-12-16 · planner 审查通过 + 修订（env 归一化 / 测试隔离 / 契约与文档面 / 邻项清单）· metis 1 轮）"
---

**优先级**: P0 | **来源**: 2026-12-15 HydraForge spoke 实测 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

## metis 结论（planner 阶段固定审查者 · 1 轮 · 覆盖本批 2 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| D1-1 测试隔离（P0） | `main()` 写真实 `os.environ["RDDF_PROJECT_ROOT"]` 后，`test_cli_all_subcommands.py` 同进程逐 subcommand 调 `main()`：前一个 param 的 tmp repo 会粘给后一个 ⇒ 后续被 state 检查截断（handler 根本没被调） | **采纳**：`tests/conftest.py` 加 autouse fixture 快照/恢复 `RDDF_PROJECT_ROOT`；AC-4 增列 `test_cli_all_subcommands.py` / `test_cli_routing.py` / `test_main_setdefault.py` / `test_cli_project_root_resolution.py` |
| D1-2 env 归一化未定（P0） | 空串 / 空白 / 相对路径 / `~` / 尾斜杠 / 不存在目录未定规则；`invariant_function_signature` 要求绝对路径 | **采纳（定案）**：`raw = (os.environ.get("RDDF_PROJECT_ROOT") or "").strip()`；空/空白 ⇒ 视同未设；否则 `os.path.abspath(os.path.expanduser(raw))`；**不做 git/worktree 归一化**（显式覆盖原样采用）；测试覆盖 `""` / `"."` / 尾斜杠 / `~` |
| D1-3 契约/文档面不一致（P0） | YAML `python_cli` 层描述仍写旧语义且引用过时行号 `:203`（现 235）；两个测试 docstring 也引用 `:203`；`openspec/specs/consolidate-resolve-project-root-helpers` 的正式 requirement 说「python_cli 不支持 env override」；`docs/adr/ADR-0066:49` 说 `resolve_project_root` 尊重 env | **采纳**：YAML `schema_version` 1→2 + `last_updated` + 重写 `layer_specific.python_cli`（`main()` 消费 env 后注入；`resolve_project_root()` 不读 env）；清两处测试 docstring 的 `:203`；**spec 不改**（该 requirement 说的是 `resolve_project_root()` 函数，本 change 不动它 ⇒ 语义仍真）；ADR-0066 的措辞误差记入 Out of Scope（architect 域） |
| D1-4 `_is_in_worktree()` 不带 root（P1） | 它只看 cwd（`__main__.py:133-178`），env 指向别的项目时仍可能打印 worktree 提示 | **采纳**：不动 `_is_in_worktree()`；写入「已知偏差」（提示行仅供参考，root/state 判定不受影响） |
| D1-5 邻项未列（P1） | `rdd_arch_cmd.py:78` / `planner_cmd.py:94` 走 `--project-root`（默认 `"."`）不读 env；`<sub> --help` 在非项目 cwd 仍被截断（help 短路在 `route()` 内）；`version` 项目外静默 exit 0（被 global-install bats 固定）；`init` 不在 `_NO_STATE_CHECK` | **采纳**：写入 Out of Scope「邻项已知、不动 + 理由」表 |
| D1-6 隐藏意图：env 指向非项目仍 exit 0（静默失败） | 稿保留 exit 0，未讨论 | **处置**：不改退出码（会动 `tests/integration/test_global_install_external_project.bats` 的既有 [`version` 静默约定]）⇒ Out of Scope，另登记 follow-up 建议 |
| D1-7 行号勘误（P1） | `:228-230` 的 state 检查实际到 `:231`（`return 0`） | **采纳**：正文坐标改为 `:228-231` |

## 架构依据

- 契约 `_lib/_resolve_project_root_contract.yaml` 的 `invariant_env_override`：非空
  `RDDF_PROJECT_ROOT` 优先。`bash_helper` / `python_wrapper` 直接支持；`python_cli` 的
  `resolve_project_root()` 函数保留「不做 env override」的层例外（归档提案
  `fix-canonical-root-contract-spec` 文档化的例外）。
- **dispatcher 层没有消费 env**：`_lib/cli/__main__.py:209` 用
  `project_root = resolve_project_root()`（cwd/git 探测）做 `:228-230` 的 `.rddf/state`
  存在性检查，直到 `:235` 才 `os.environ.setdefault("RDDF_PROJECT_ROOT", project_root)`。
- 各 handler 读的是 `os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()`
  （如 `_lib/cli/guide_cmd.py:50`）⇒ **dispatcher 用于 state 判定/注入的根与 handler 实际
  使用的根可以是两个不同路径**。
- 既有相关提案（均已归档）：`fix-33-handlers-project-root-anti-pattern`（handler 侧统一
  读 env）、`fix-rddf-init-broken-layout`（`setdefault` 保护外部 env）、
  `fix-canonical-root-contract-spec`（CLI 层例外）。本提案只修 **dispatcher 层的 env
  消费与单次解析**，不改 `resolve_project_root()` 的 git/submodule/worktree 语义。

## Why

**复现**（HydraForge，2026-12-15）：

```bash
mkdir -p /tmp/opencode/rddfprobe && cd /tmp/opencode/rddfprobe
RDDF_PROJECT_ROOT=/workspace/main/HydraForge rddf guide
# → ℹ️  not a rdd-workflow project (no /tmp/opencode/rddfprobe/.rddf/state)   (exit 0)

RDDF_PROJECT_ROOT=/workspace/main/HydraForge rddf doctor --category improvement-status
# → 正常运行（doctor 在 __main__._NO_STATE_CHECK 中）
```

- 任何不在 `_NO_STATE_CHECK`（`_lib/cli/__main__.py:226`）内的子命令，从任意 cwd 带
  `RDDF_PROJECT_ROOT` 调用都会被 state 检查提前截断并 exit 0 —— 公开的 env override
  入口对这类命令失效，而且 exit 0 是「安静失败」。
- 同一 env 在不同子命令上语义相反（doctor/status 走 handler 读 env；guide/deps/feature
  被 dispatcher 按 cwd 截断）⇒ 调用者无法依赖一个确定的项目根契约。
- 契约文件 `layer_specific.python_cli` 的「`cli_main.main()` 入口注入 env，所以
  `rddf <sub>` 得到 env override」这一句只对 handler 生效，对 dispatcher 自身的 state
  检查不成立。

## 范围

**In Scope**:
- `_lib/cli/__main__.py::main`：单次解析 `project_root`，优先级明确为
  `RDDF_PROJECT_ROOT`（strip 后非空）> `resolve_project_root()`（cwd/git，语义不变）；
  state 检查（`:228-231`）与 handler 注入都用同一个值（`_is_in_worktree()` 提示行仍按
  cwd，见下方「已知偏差」）。
- **env 归一化（定案）**：`raw = (os.environ.get("RDDF_PROJECT_ROOT") or "").strip()`；
  空 / 纯空白 ⇒ 视同未设；否则 `os.path.abspath(os.path.expanduser(raw))`；**不做
  git/worktree 归一化**（显式覆盖原样采用）。
- 解析结果以 `os.environ["RDDF_PROJECT_ROOT"] = project_root` 注入（而不是
  `setdefault`：外部 env 非空时新解析值本身就等于外部值 ⇒ 赋值是 no-op，`setdefault`
  的「保护外部 env」语义仍成立，但其旧语义与 cwd state 检查分裂正是本 bug）。
- `tests/conftest.py` 加 autouse fixture 快照/恢复 `RDDF_PROJECT_ROOT`（`main()` 现在写
  真实 env，同进程多 param 的 `test_cli_all_subcommands.py` 会互相污染）。
- 新增回归测试（`tests/unit/test_cli_dispatcher_project_root_env.py`）。
- 契约/文档面同批：`_lib/_resolve_project_root_contract.yaml` 的
  `layer_specific.python_cli` 描述 + `schema_version` 1→2 + `last_updated`；清掉
  `_lib/_resolve_project_root_contract.yaml:33` 与两处测试 docstring 的过时 `:203` 行号引用
  （`resolve_project_root()` 函数本身仍不读 env，层例外保留）。

**Out of Scope**:
- 不为所有子命令新增 `--project-root` 参数（属另一提案，本提案只统一 env 与单次解析）。
- 不改 `resolve_project_root()` 的 git / submodule / worktree 语义（ADR-0033）。
- 不改 `_NO_STATE_CHECK` 的成员集合与含义。
- 不改各 handler 内部读 env 的代码（`fix-33-handlers-...` 已收口）。
- **邻项已知、不动 + 理由**：

| 邻项 | 现状 | 为什么不动 |
|---|---|---|
| `_lib/cli/rdd_arch_cmd.py:78` / `planner_cmd.py:94` | 走 `--project-root`（默认 `"."`），不读 env | 另一提案（`--project-root` 语义），不属于本稿「dispatcher 单次解析」 |
| `<sub> --help` 在非项目 cwd | 仍被 state 检查截断（help 短路在 `route()` 内，`_lib/cli/__init__.py:303`） | 属 `route()` 内部行为，本稿只改 `main()` 的根解析 |
| `version` 项目外 | 静默 exit 0 | 被 `tests/integration/test_global_install_external_project.bats:66-79` 固定 ⇒ 顺手改会红 |
| `init` 不在 `_NO_STATE_CHECK` | 从无 env 任意 cwd 调仍被截断 | 属 `_NO_STATE_CHECK` 成员集合（本稿不改） |
| `openspec/specs/consolidate-resolve-project-root-helpers` 的 `python-cli-satisfies-contract` | 写「python_cli 不支持 env override」 | 该 requirement 说的是 `resolve_project_root()` 函数，本 change 不动它 ⇒ 语义仍真，无需 delta |
| `docs/adr/ADR-0066:49` | 说 `resolve_project_root` 尊重 `RDDF_PROJECT_ROOT`（现不实） | ADR 文本属 architect 域；记 follow-up，不在本稿改 ADR |
| env 指向非项目时仍 exit 0（静默） | 是（`:228-231`） | 改退出码会动既有约定；Out of Scope，已登记 follow-up |

**已知偏差**（不修，但写明）：`_is_in_worktree()`（`__main__.py:133-178`）只看 cwd，
env 跨项目指向时若 cwd 恰在 worktree，会打印一行「running from worktree, reading state
from …」——提示行仅供参考，root / state 检查以 `project_root` 为准，不受影响。

## What Changes

- `_lib/cli/__main__.py`：在 `main()` 里按上述优先级解析一次 `project_root`；将其用于
  `state_dir` 检查与 `os.environ["RDDF_PROJECT_ROOT"] = project_root`。
- 新测试（建议 `tests/unit/test_cli_dispatcher_project_root_env.py`）：
  1. `RDDF_PROJECT_ROOT=<real> ` + cwd=非 git 临时目录 ⇒ `main(["guide"])` 不被
     `not a rdd-workflow project` 分支截断（输出/退出码与在项目根内一致）；
  2. `RDDF_PROJECT_ROOT` 未设 + cwd 在 git repo ⇒ 仍走 `resolve_project_root()`；
  3. 断言 handler 看到的 `RDDF_PROJECT_ROOT` == dispatcher 解析值。
- `_lib/_resolve_project_root_contract.yaml`：`layer_specific.python_cli` 增补一句
  「`cli_main.main()` 在调用 resolver 前先读 `RDDF_PROJECT_ROOT` 作为 dispatcher 根；
  `resolve_project_root()` 函数自身仍不读 env」。
- 可选：同步 `docs/` 中解释 `RDDF_PROJECT_ROOT` 优先级的说明（若存在与实际不符处）。

## Acceptance

- [ ] **AC-1（复现转绿）** 在非 git 临时目录执行 `RDDF_PROJECT_ROOT=<真实项目> rddf guide`
  ⇒ 不打印 `not a rdd-workflow project`，输出反映 `<真实项目>`（`.arch-handoff.json` /
  roadmap 状态等），退出码与在项目根内执行一致。
- [ ] **AC-2（单一解析源 + env 归一化）** `_lib/cli/__main__.py` 中 `project_root` 只解析一次；
  `.rddf/state` 检查（`:228-231`）与写入 `os.environ` 用的是同一个值；不再出现
  `setdefault` 保留旧 env 而 state 检查用 cwd 根的分裂形态。归一化规则（定案）：
  `raw = (os.environ.get("RDDF_PROJECT_ROOT") or "").strip()`；空 / 纯空白 ⇒ 视同未设；
  非空 ⇒ `os.path.abspath(os.path.expanduser(raw))`；不做 git/worktree 归一化。
- [ ] **AC-3（优先级与回归）** 新测试覆盖：`RDDF_PROJECT_ROOT=<A>` + cwd=`<B>` 用 `<A>`；
  env 未设 + git repo 仍用 `resolve_project_root()`；env 归一化矩阵（`""` / 纯空白 / `"."` /
  尾斜杠 / `~`）；现有 `tests/unit/test_resolve_project_root_contract_python.py` 全绿
  （resolver 语义未动）。
- [ ] **AC-4（测试隔离 + 回归门）** `tests/conftest.py` 的 autouse fixture 快照/恢复
  `RDDF_PROJECT_ROOT`；`./test.sh --gates` 绿；`tests/unit/test_cli_guide.py`、
  `test_cli_all_subcommands.py`、`test_cli_routing.py`、`test_main_setdefault.py`、
  `test_cli_project_root_resolution.py` 全绿。
- [ ] **AC-5（非目标不变）** `_NO_STATE_CHECK` 成员（`doctor` / `status` / `openspec` /
  `layout` / `setup` / `env-bootstrap` / `commit-gate`）在项目外仍可运行，行为不变。
- [ ] **AC-6（契约/文档同步）** `_lib/_resolve_project_root_contract.yaml`：`schema_version`
  1→2 + `last_updated` + `layer_specific.python_cli` 写明「`main()` 消费 env 后注入、
  `resolve_project_root()` 不读 env」；两处测试 docstring 的过时 `:203` 行号引用清除
  （`test_resolve_project_root_contract_python.py` / `test_cli_project_root_resolution.py`）。
- [ ] **AC-7（已知邻项文档化）** 本文件 Out of Scope「邻项已知、不动 + 理由」表在位（4 邻项 +
  spec/ADR 处置，可 grep 判）。

## Capabilities

- `RDDF_PROJECT_ROOT` 在 dispatcher 与 handler 两层一致生效：从任意 cwd 调用非
  `_NO_STATE_CHECK` 子命令也按 env 指向的项目求值。
- 不新增子命令/参数；不改变 `resolve_project_root()` 的 git 语义。

## Impact

- 影响面：`_lib/cli/__main__.py`（约 3–5 行）+ 1 个新单测 + 1 句契约文档说明。
- 风险：低。若调用方依赖「env 已设但 dispatcher 仍按 cwd 截断」的旧行为（无测试断言）
  才可能回归；跑 `test_resolve_project_root_contract_python.py` / `test_cli_guide.py`
  与 `rddf <sub>` smoke 覆盖。
- 回滚：单文件回退。
