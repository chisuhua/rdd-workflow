# own-planner-handoff-archive-prune Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `.planner-handoff.json` 的**两份名单**（`proposals_ready` 与 `awaiting_builder`）在 change 归档后同时收敛 —— 归档侧是唯一实现点；planner 写入侧只做一次性自愈；读取侧不过滤。

**Architecture**: 一处 Python 实现（`_lib/planner_handoff.py`）负责两份名单的剪枝与写入侧自愈；`_lib/archive.sh` 的归档收尾经**同一个** shell 包装调用它（不新增写入者）。精确串匹配、原子写、幂等、绝不抛异常（记账失败不得让归档失败）。

**Tech Stack**: Python 3（`_lib/planner_handoff.py`）、bash（`_lib/archive.sh` + `skills/rdd-builder/scripts/phase3_archive.sh`）、pytest（单测）、bats（集成）。

---

## 裁决（已定，实施前落地 · 2026-12-06 用户裁决）

> 归档成功后由 `archive_change` 统一剪 `proposals_ready` + `awaiting_builder`（**仓内只有这一处**实现 `proposals_ready` 清理逻辑）；planner 写入侧只做**一次性自愈**（写入时过滤掉已 `archived` 的条目）；**读取侧不加过滤** ⇒ 判据仍只有「archived 状态」一处。

- 被否方案 ①：只在读取侧过滤 —— 判据落到读取方，任何第二个读取方都要重复实现 ⇒ 第二套判定标准。
- 被否方案 ②：planner 写入侧独占清理 —— 归档侧缺剪枝，归档后仍留条目（当前实测形态）。

## 事实核对（实现前必读，均已实测）

- `_lib/planner_handoff.py::prune_awaiting_builder` 目前**只剪 `awaiting_builder`**；`write_planner_handoff` 对 `proposals_ready` **原样写入、零过滤** ⇒ 实测症状：`.planner-handoff.json::proposals_ready` = `["fix-worktree-mode-integrity", "align-rddf-session-delegate-identity"]`，两者早已 `archived`。
- 消费侧：`_lib/workflow_synthesizer.py:298` 读 `proposals_ready` 得出 `proposals_ready=N`；`skills/rdd-builder/SKILL.md` 让 agent 查 `awaiting_builder` 决定是否进 P0。
- 活规范 delta 已生成：`openspec/changes/own-planner-handoff-archive-prune/specs/agent-interface-contracts/spec.md`（MODIFIED `stage-recommendation-reads-v4-handoffs`，5 个既有场景逐字保留 + 新场景「归档后仍查询推荐」）⇒ 归档时并入主规范。
- **`python3 -c '…'` 载荷内禁止出现单引号**（`tests/unit/test_no_shell_python_quote_escape.py` 是 lint，见 `fix-archive-prune-log-escape`）⇒ 本次改 `_lib/archive.sh` 的载荷时必须遵守。
- `tests/unit/test_planner_handoff_prune.py` 现有 7 个用例针对旧函数名 `prune_awaiting_builder` ⇒ 改名会连带更新（AC-1 的 grep 判据要求「唯一实现」，改名让名字不再说谎）。
- `prune_awaiting_builder` 的调用点只有两处：`_lib/archive.sh`（定义 + 3 处内部调用）与 `skills/rdd-builder/scripts/phase3_archive.sh:302`（1 处）。

---

### Task 1: 单一剪枝实现覆盖两份名单 + 写入侧一次性自愈

**Files:**
- Modify: `_lib/planner_handoff.py`（`prune_awaiting_builder` → `prune_change_from_handoff`；新增 `_archived_change_names`；`write_planner_handoff` 加自愈）
- Test: `tests/unit/test_planner_handoff_prune.py`

- [ ] **Step 1: 先写失败的单测**

在 `tests/unit/test_planner_handoff_prune.py` 里把导入改为新名并追加用例（既有 7 个用例保留，只改函数名调用）：

```python
from _lib.planner_handoff import prune_change_from_handoff, write_planner_handoff


def _write_both_lists(root: Path, ready, awaiting) -> Path:
    path = _write_handoff(root, awaiting)
    doc = _read(path)
    doc["proposals_ready"] = list(ready)
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def _write_iteration(root: Path, changes) -> None:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "iteration.json").write_text(
        json.dumps({"version": 7, "changes": changes}, indent=2), encoding="utf-8")


def test_prunes_both_lists(tmp_path):
    path = _write_both_lists(tmp_path, ["demo", "other"], ["demo", "other"])
    assert prune_change_from_handoff(str(tmp_path), "demo") is True
    doc = _read(path)
    assert doc["awaiting_builder"] == ["other"]
    assert doc["proposals_ready"] == ["other"]


def test_exact_match_only_similar_names_survive(tmp_path):
    path = _write_both_lists(tmp_path, ["demo", "demo-2", "DEMO"], ["demo"])
    assert prune_change_from_handoff(str(tmp_path), "demo") is True
    doc = _read(path)
    assert doc["proposals_ready"] == ["demo-2", "DEMO"]
    assert doc["awaiting_builder"] == []


def test_write_side_self_heal_drops_archived_entries(tmp_path):
    _write_iteration(tmp_path, [{"name": "old-change", "status": "archived"},
                                 {"name": "live-change", "status": "in_worktree"}])
    write_planner_handoff(str(tmp_path), ["old-change", "live-change"], 1, [], "sprint-x",
                           awaiting_builder=["old-change"])
    doc = _read(tmp_path / ".rddf" / "state" / ".planner-handoff.json")
    assert doc["proposals_ready"] == ["live-change"]
    assert doc["awaiting_builder"] == []
```

- [ ] **Step 2: 跑测试 ⇒ 应红（函数不存在 / 名单未收敛）**

Run: `python3 -m pytest tests/unit/test_planner_handoff_prune.py -q`
Expected: FAIL（`ImportError: cannot import name 'prune_change_from_handoff'`）

- [ ] **Step 3: 最小实现**

`_lib/planner_handoff.py`：

1. 把 `prune_awaiting_builder` 改名为 `prune_change_from_handoff`，并让它**同时**剪两份名单（精确串匹配、原子写、幂等、不抛异常）：

```python
def prune_change_from_handoff(project_root: str, change_name: str) -> bool:
    """Remove ``change_name`` from BOTH lists of ``.planner-handoff.json``.

    裁决（own-planner-handoff-archive-prune，2026-12-06）：归档侧是**唯一**
    实现 ``proposals_ready`` 清理的地方 —— 同一处同时剪 ``awaiting_builder``
    与 ``proposals_ready``，判据只有「archived 状态」一处（读取侧不过滤）。

    Contract:
      * **两份名单同时收敛** —— 不出现「一半清一半留」；
      * **精确串匹配** —— `demo` 的剪枝不会动 `demo-2` / `DEMO`；
      * **idempotent** — 剪一个不在名单里的名字是 no-op（返回 False）；
      * **never raises** — 缺文件 / 损坏 / 名单不是数组 ⇒ no-op（记账失败绝不能
        让归档失败）；
      * **atomic** — ``os.replace``，并发读者不会看到半截文件。
    """
```

2. 新增读取已归档 change 名的私有helper（写入侧自愈用）：

```python
def _archived_change_names(project_root: str) -> set[str]:
    """已归档 change 名（``iteration.json`` 里 ``status == "archived"``）。

    缺失 / 损坏 / 结构不符 ⇒ 空集（自愈不得让写入失败）。
    """
```

3. `write_planner_handoff` 在组装 `handoff` 之前过滤两份名单：

```python
    archived = _archived_change_names(project_root)
    ready = [n for n in list(proposals_ready) if n not in archived]
    waiting = [n for n in list(awaiting_builder or []) if n not in archived]
```
   并把 `handoff` 里的 `proposals_ready` / `awaiting_builder` 改用 `ready` / `waiting`。

- [ ] **Step 4: 跑测试 ⇒ 应绿**

Run: `python3 -m pytest tests/unit/test_planner_handoff_prune.py -q`
Expected: 全部通过（既有 7 个 + 新增 3 个）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；全部 task 完成后在 worktree 分支上统一提交。

### Task 2: 接线 —— 归档侧唯一调用点

**Files:**
- Modify: `_lib/archive.sh`（`prune_planner_handoff_awaiting` → `prune_planner_handoff_change`；载荷改用新函数名 + 双名单成功消息）
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh:302`（调用点改名）

- [ ] **Step 1: 改名 + 更新 python 载荷（载荷内禁止单引号）**

`_lib/archive.sh`：

- 函数名 `prune_planner_handoff_awaiting` → `prune_planner_handoff_change`（含 3 处内部调用：约 1322 / 1382 行，以及 phase3 的调用点）；
- 载荷内：`from _lib.planner_handoff import prune_change_from_handoff`，
  `pruned = prune_change_from_handoff(os.environ["MAIN_ROOT"], sid)`；
- 成功消息改成两份名单口径：`print(f"♻️  planner-handoff: 已从 awaiting_builder / proposals_ready 移除 {sid}")`；
- 函数头注释补一句裁决来源。

`skills/rdd-builder/scripts/phase3_archive.sh:302`：`prune_planner_handoff_awaiting "$CHANGE_NAME" "$PROJECT_ROOT"` → `prune_planner_handoff_change ...`。

- [ ] **Step 2: 确认没有漏掉的调用点**

Run: `grep -rn "prune_planner_handoff_awaiting\|prune_awaiting_builder" --include=*.sh --include=*.py . | grep -v "^./docs"`
Expected: 无输出（全部改名完成）

- [ ] **Step 3: 引号 lint 仍绿**

Run: `python3 -m pytest tests/unit/test_no_shell_python_quote_escape.py -q`
Expected: 4 passed（载荷内零单引号）

- [ ] **Step 4: shell 语法检查**

Run: `bash -n _lib/archive.sh && bash -n skills/rdd-builder/scripts/phase3_archive.sh`
Expected: 无输出（语法 OK）

- [ ] **Step 5: Defer commit**

### Task 3: 集成断言（bats）

**Files:**
- Create: `tests/integration/test_planner_handoff_archive_prune.bats`

- [ ] **Step 1: 写 bats**

```bash
#!/usr/bin/env bats
# tests/integration/test_planner_handoff_archive_prune.bats
# `own-planner-handoff-archive-prune`: the planner handoff is the authority for
# stage recommendation; an ARCHIVED change must not stay in `proposals_ready`
# (nor in `awaiting_builder`) — the archive side is the single pruning site.

load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    FIXTURE="$(mktemp -d)"
    mkdir -p "$FIXTURE/.rddf/state"
}

teardown() {
    cd /
    rm -rf "$FIXTURE"
}

_write_handoff() {
    cat > "$FIXTURE/.rddf/state/.planner-handoff.json" <<JSON
{"schema": "planner-handoff-v1", "version": 1, "owner": "rdd-planner",
 "proposals_ready": ["demo-change", "demo-change-2", "live-change"],
 "awaiting_builder": ["demo-change"],
 "recommended_route": "complex"}
JSON
}

_read_lists() {
    python3 -c "
import json
d = json.load(open('$FIXTURE/.rddf/state/.planner-handoff.json'))
print(json.dumps({'ready': d.get('proposals_ready'), 'awaiting': d.get('awaiting_builder')}))
"
}

@test "archive side: both lists lose the archived change, similar names survive" {
    _write_handoff
    run bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'"
    [ "$status" -eq 0 ]
    [[ "$output" == *"已从 awaiting_builder / proposals_ready 移除 demo-change"* ]]

    run _read_lists
    [ "$status" -eq 0 ]
    [[ "$output" == *'"ready": ["demo-change-2", "live-change"]'* ]]
    [[ "$output" == *'"awaiting": []'* ]]
}

@test "archive side: pruning is idempotent (no error, no state change)" {
    _write_handoff
    bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'" >/dev/null
    local before
    before="$(cat "$FIXTURE/.rddf/state/.planner-handoff.json")"
    run bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'"
    [ "$status" -eq 0 ]
    [ "$(cat "$FIXTURE/.rddf/state/.planner-handoff.json")" = "$before" ]
}

@test "write side: an archived change never lands in the handoff (self-heal)" {
    cat > "$FIXTURE/.rddf/state/iteration.json" <<'JSON'
{"version": 7, "changes": [{"name": "old-change", "status": "archived"},
                          {"name": "live-change", "status": "in_worktree"}]}
JSON
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.planner_handoff import write_planner_handoff
write_planner_handoff('$FIXTURE', ['old-change', 'live-change'], 1, [], 'sprint-x',
                       awaiting_builder=['old-change'])
"
    [ "$status" -eq 0 ]
    run python3 -c "
import json
d = json.load(open('$FIXTURE/.rddf/state/.planner-handoff.json'))
print(json.dumps({'ready': d['proposals_ready'], 'awaiting': d['awaiting_builder']}))
"
    [[ "$output" == *'"ready": ["live-change"]'* ]]
    [[ "$output" == *'"awaiting": []'* ]]
}

@test "recommender input: the archived change is not a ready candidate" {
    # AC-7: the handoff is the recommender's input; an archived change must
    # not be listed there as a candidate.
    _write_handoff
    bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'" >/dev/null
    run python3 -c "
import json
d = json.load(open('$FIXTURE/.rddf/state/.planner-handoff.json'))
ready = d.get('proposals_ready') or []
print('demo-change' in ready, len(ready))
"
    [ "$status" -eq 0 ]
    [[ "$output" == "False 2" ]]
}
```

- [ ] **Step 2: 跑 bats ⇒ 应全绿**

Run: `bats tests/integration/test_planner_handoff_archive_prune.bats`
Expected: 4/4 ok

- [ ] **Step 3: 隔离门**

Run: `bash tests/scripts/check_test_isolation.sh`
Expected: ✅ No test isolation violations

- [ ] **Step 4: 既有相关套件回归**

Run: `python3 -m pytest tests/unit/test_planner_handoff_prune.py tests/unit/test_no_shell_python_quote_escape.py -q && bats tests/integration/test_archive_planner_handoff_prune.bats`
Expected: 全绿

- [ ] **Step 5: Defer commit**

### Task 4: 全量门 + 回归 + 提交

**Files:**
- Modify: `openspec/changes/own-planner-handoff-archive-prune/design.md`（裁决与实现记录）

- [ ] **Step 1: design.md 定稿**

写明：裁决原文与被否方案、per-root 落点（`proposals_ready` 在 handoff，archived 状态在 `iteration.json`）、单一实现点（grep 判据）、写入侧自愈与读取侧不过滤的边界、已知限制（无 FileLock 仍成立）。

- [ ] **Step 2: AC-1 的 grep 判据复核**

Run: `grep -rn "proposals_ready" --include=*.py --include=*.sh . | grep -v "^./docs" | grep -v "^./tests"`
Expected: 清理逻辑**只**出现在 `_lib/planner_handoff.py`（写 + 剪同一模块）；其它位置只有消费（synthesizer 读计数）

- [ ] **Step 3: 本地门**

Run: `./test.sh --gates`
Expected: ALL PASSED

- [ ] **Step 4: 全量回归**

Run: `BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240 ./test.sh --full --regression`
Expected: 0 新增失败

- [ ] **Step 5: worktree 内提交**

Run: `git add _lib/planner_handoff.py _lib/archive.sh skills/rdd-builder/scripts/phase3_archive.sh tests/unit/test_planner_handoff_prune.py tests/integration/test_planner_handoff_archive_prune.bats .rddf/plans/own-planner-handoff-archive-prune.md && git commit -m "fix(planner-handoff): 归档后 proposals_ready 与 awaiting_builder 同时收敛 —— 归档侧唯一剪枝点 + 写入侧一次性自愈"`
Expected: commit 成功（commit-gate 绿）
