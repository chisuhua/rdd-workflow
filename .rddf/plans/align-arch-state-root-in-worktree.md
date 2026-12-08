# align-arch-state-root-in-worktree

**Goal**: 让 state-only 入口（`write_arch_handoff.sh` / `arch_quality_report.sh`）在 linked worktree 下把 **state 写 canonical、artifact 读 cwd**，并在 change worktree 里响亮拒绝 —— 闭合段 1 留下的类外形态（arch 门假绿 + planner 前置硬阻断且根因不可见）。

**Architecture**: 三处结构性改动 + 一处保护。(1) 两入口拆 `tool_root`（`BASH_SOURCE/../..`）/ `artifact_root`（`--show-toplevel` 物理路径）/ `state_root`（`_resolve_project_root`），四个写入落点（handoff / quality report / planner-feedback / friction log）全走 `state_root`；入口层做 `cd … && pwd -P` 归一，**不改 resolver**。(2) Python 侧 `ArchQualityReport.verify(artifact_root, state_root)`：handoff 从 `state_root` 读，取出的 `adr_dir`/`roadmap_path`/`architecture_dir`/`adr_pattern` 在 `artifact_root` 下 join（这是 F3 的核心：四个 artifact 检查都依赖 handoff 的相对路径）。`write_arch_handoff(project_root, ..., state_root=None)` 与 `compute_planner_feedback(artifact_root, state_root=None)` 用默认值向后兼容。(3) 形态分治：判据 1（`<state_root>/.rddf/wt/` 前缀）单独生效；判据 2（branch `openspec/*`）/ 3（树内同名 change 目录）**仅在 cwd 是 linked worktree（`toplevel != main_repo_root`）时生效**（否则主仓在 openspec 分支上会被误拒）。函数化拒绝：两入口 `return 3`，调用点 `|| exit 3`。

**Tech Stack**: bash（两入口 + SKILL 调用点）、Python 3.11（`arch_quality_gate` / `write_arch_handoff` / `planner_feedback`）、pytest、bats。

## 审查记录

**metis**（planner 阶段 1 轮，23 条）：逐条处置见 `.rddf/improvements/align-arch-state-root-in-worktree.md` 的 §metis 结论。关键修正：sourced 函数用 `return 3`、判据 2/3 合取、`_read_handoff` 归属、`PROJECT_ROOT` 在 (b) 下是 artifact 根。

**oracle**：ADR-0066 阶段已审（REJECT → 10 条闭合并入 ADR）。本 plan 是执行层，不另审。

**Risks / Assumptions**:

- `state_root` 用 `skills/_lib/orchestrator_entry.sh::_resolve_project_root` 的语义；bash 解析后**显式传参**给 Python（Python 的 `resolve_project_root()` 不读 `RDDF_PROJECT_ROOT`）。
- 归一在入口层；`main_repo_root` / `_resolve_project_root` 不动。
- `write_arch_handoff_env.py` 的 `PROJECT_ROOT` 仍是主输入；`STATE_ROOT` 可选（不设 ⇒ 回落 `PROJECT_ROOT`）。
- `test_stage_entry_root_write_points.py` 的「恰好一条 `PROJECT_ROOT="${...:-...}"`」约束 ⇒ 变量**不能改名**，新根用 `STATE_ROOT=` 行承载。

---

### Task 1: 三角色拆分 + 四个写入落点 + env 兼容

**Files:**
- Modify: `skills/rdd-arch/scripts/write_arch_handoff.sh`（`PROJECT_ROOT` 语义定为 artifact 根；新增 `STATE_ROOT` + `TOOL_ROOT`；后置钩子分别传参）
- Modify: `skills/rdd-arch/scripts/arch_quality_report.sh`（同上；state 写出路径走 `STATE_ROOT`）
- Modify: `skills/rdd-arch/scripts/write_arch_handoff.py`（签名加 `state_root=None`；artifact 读用 `project_root`、state 写用 `state_root`）
- Modify: `skills/rdd-arch/scripts/write_arch_handoff_env.py`（读 `STATE_ROOT`，缺省回落 `PROJECT_ROOT`）
- Modify: `_lib/planner_feedback.py`（`compute_planner_feedback` / `safe_recompute_planner_feedback` 加 `state_root=None`；`worktree_root`/`branch`/`codebase_commit` 取 artifact 根，lock/读 handoff/写 feedback 取 state 根）
- Test: `tests/integration/test_arch_state_root_alignment.bats`（新建）

- [ ] **Step 1: Write the failing test** —— 新 bats：worktree 里跑 `write_arch_handoff` ⇒ 四个 state 文件在 canonical、worktree 侧没有；`.arch-handoff.json` 的 `artifact_root` 字段 == worktree 物理路径；`write_arch_handoff_env.py` 只设 `PROJECT_ROOT` ⇒ 行为不变（state 与 artifact 同根）。
- [ ] **Step 2: Run test to verify it fails** —— `bats tests/integration/test_arch_state_root_alignment.bats` ⇒ 红（state 仍在 worktree）。
- [ ] **Step 3: Write minimal implementation** —— 两入口：
  ```bash
  ARTIFACT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  ARTIFACT_ROOT="$(cd "$ARTIFACT_ROOT" && pwd -P)" || return 0
  STATE_ROOT="${STATE_ROOT:-$(bash -c 'source "$1/skills/_lib/orchestrator_entry.sh"; _resolve_project_root' _ "$ARTIFACT_ROOT")}"
  STATE_ROOT="$(cd "$STATE_ROOT" && pwd -P)"
  TOOL_ROOT="$SCRIPT_DIR/../.."   # 已物理化
  ```
  四个写入点全部 `$STATE_ROOT`；`discover_adr_dir` 等仍用 `$ARTIFACT_ROOT`；`sys.path.insert` 用 `$TOOL_ROOT`。
  Python 侧 `write_arch_handoff(..., state_root=None)`：`state_dir = Path(state_root or project_root)/".rddf"/"state"`。
- [ ] **Step 4: Run test to verify it passes** —— 同一 bats 全绿；`python3 -m pytest tests/unit/test_planner_feedback_*.py -q` 绿（单参调用保持兼容）。
- [ ] **Step 5: Defer commit** —— 三个 Task 完成后统一提交（P2.5 评审前）。

### Task 2: Python 双根门 + version 兼容

**Files:**
- Modify: `_lib/arch_quality_gate.py`（`verify(artifact_root, state_root=None)`；`_read_handoff(state_root)`；`ctx` 带双根；四个 artifact check 的路径在 `artifact_root` 下 join；`_check_handoff_actionable` 接受 `version in (1,3)`）
- Test: `tests/unit/test_arch_quality_gate.py`（新增双根用例）、`tests/unit/test_file_size_gate.py`（既有单参调用走默认）

- [ ] **Step 1: Write the failing test** —— 构造 A 树（ghost ADR）+ B 树（handoff）：`verify(A, B)` ⇒ `arch_alignment` 检出 A 的 ghost（False）、`arch_handoff_actionable` 读 B 的 handoff（True）；`version: 3` 的 handoff ⇒ 该 check 不报 warning（对照：现状恒 warning）。
- [ ] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_arch_quality_gate.py -q` ⇒ 红。
- [ ] **Step 3: Write minimal implementation** —— `verify(artifact_root, state_root=None)`；`ctx = {"artifact_root": artifact_root, "state_root": state_root or artifact_root}`；`_read_handoff(ctx["state_root"])`；join 用 `ctx["artifact_root"]`；`if data.get("version") not in (1, 3): return (False, "warning")`。
- [ ] **Step 4: Run test to verify it passes** —— 同一 pytest 绿 + `python3 -m pytest tests/unit/test_arch_quality_gate.py tests/unit/test_file_size_gate.py -q` 全绿。
- [ ] **Step 5: Defer commit**。

### Task 3: 形态分治保护 + 函数化拒绝 + 消费者 + ledger + delta

**Files:**
- Modify: `skills/rdd-arch/scripts/write_arch_handoff.sh`、`arch_quality_report.sh`（判据 + `return 3`）
- Modify: `skills/rdd-arch/SKILL.md`（`:147` 的 `--project-root` 改 canonical；`:562-563,595-596` 调用点 `|| exit 3`）
- Modify: `tests/unit/test_stage_entry_root_write_points.py`（两文件 `registered`→`aligned`、`state-only-pending`→`state-root-aligned`；`PATTERNS` 加 `state-root-default`）
- Test: `tests/integration/test_arch_state_root_alignment.bats`（追加拒绝用例）、`tests/integration/test_worktree_stage_guard.bats`（不回归）

- [ ] **Step 1: Write the failing test** —— ① change worktree ⇒ `return 3` → 调用点 `exit 3` + token `change worktree`；② 手工 `git worktree add ../x`（branch `openspec/*`）⇒ 拒绝；③ 主仓根 + `openspec/*` 分支 + 树内 change 目录 ⇒ **不拒绝**；④ 持久 worktree + `RDDF_ALLOW_WORKTREE_STATE=1` ⇒ 放行；⑤ change worktree + 同开关 ⇒ **仍拒绝**；⑥ `RDDF_PROJECT_ROOT` 指向 worktree ⇒ 拒绝 + token `state root is not canonical`；⑦ 拒绝时 `rddf_session_hook_close` 不执行。
- [ ] **Step 2: Run test to verify it fails** —— 同一 bats ⇒ 红。
- [ ] **Step 3: Write minimal implementation**
  ```bash
  _arch_state_root_guard() {           # 返回 0 放行 / 3 拒绝（消息已打）
    local top="$ARTIFACT_ROOT" main
    main="$(bash -c 'source "$1/skills/_lib/worktree.sh"; main_repo_root' _ "$TOOL_ROOT")"
    main="$(cd "$main" 2>/dev/null && pwd -P)" || return 0
    [ "$STATE_ROOT" = "$main" ] || { _arch_refuse "state root is not canonical"; return 3; }
    case "$ARTIFACT_ROOT/" in
      "$main"/.rddf/wt/*) [ "${RDDF_ALLOW_WORKTREE_STATE:-}" = "1" ] && return 0; _arch_refuse "change worktree"; return 3 ;;
    esac
    if [ "$top" != "$main" ]; then        # 仅 linked worktree 下判 2/3
      [ "${RDDF_ALLOW_WORKTREE_STATE:-}" = "1" ] && return 0
      case "$(git -C "$top" rev-parse --abbrev-ref HEAD 2>/dev/null)" in openspec/*) _arch_refuse "change worktree"; return 3 ;; esac
      local b; b="$(git -C "$top" rev-parse --abbrev-ref HEAD 2>/dev/null | sed 's#^openspec/##')"
      [ -n "$b" ] && [ -d "$top/openspec/changes/$b" ] && { _arch_refuse "change worktree"; return 3; }
    fi
    return 0
  }
  ```
  ⚠ 各部分失败一律 `return 0`（fail-open）；`_arch_refuse` 打印 `❌ ...（change worktree）... cd <canonical>`。
  调用点：`write_arch_handoff || exit 3`；`run_arch_quality_report || exit 3`。
- [ ] **Step 4: Run test to verify it passes** —— bats 全绿 + `bats tests/integration/test_worktree_stage_guard.bats`（31 条）不回归 + `./test.sh --gates` + `./test.sh --quick`。
- [ ] **Step 5: Defer commit**。
