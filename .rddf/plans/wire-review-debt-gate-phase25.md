# wire-review-debt-gate-phase25 Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 ADR-0014 的「遗留债务必须登记」门重新有生产调用点（接在 rdd-builder P2.5 的 4 选项决策之前），并消除「扫不到 / 扫错人」的假绿与假红。

**Architecture:** `_lib/review_debt_checker.py` 作单一真源（TODO 词表 + ticket 豁免 + 双根扫描 + diff 限定），`phase2_5_review.sh` 在 HARD pause 前调它并以退出码 8 阻断（6 已被 deps gate 占用），旁路走 `SKIP_REVIEW_DEBT*` + 既有 bypass 审计；测试分「入口行为」与「结构断言」两层，后者专门防止调用方再次蒸发。

**Tech Stack:** Python 3.11（pathlib / subprocess / datetime-aware）、Bash、bats、pytest、ruff、mypy strict。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/review_debt_checker.py` | TODO/ticket 模式真源；`check_review_debt_recorded()` 的扫描与判定 |
| `skills/rdd-builder/scripts/phase2_5_review.sh` | P2.5：在 4 选项 pause（`:93`）前跑债务门，exit 6 / skip / 审计 |
| `skills/rdd-builder/SKILL.md` | P2.5 退出码与 skip 变量的文档落点 |
| `skills/rdd-doctor/scripts/checks/review_debt_check.py` | 改为 import 模式真源，删本地重复定义 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_review_debt_checker.py` | ticket 豁免、双根、diff 回退、tz 比较 |
| `tests/integration/test_ship_review_phase25_helper.bats` | 经真入口的阻断/放行矩阵 + 结构断言 + 判别力 |

### 范围让渡（不在本 plan）

`_lib/gate.py::_check_review_debt_recorded` 的删除属 `retire-gate-mechanism-registry`（`ADR-0068` D1）⇒
本 plan **不碰 `_lib/gate.py`**，只加一条「不得复活该函数」的断言。

---

### Task 1: ticket 豁免上提到 `_lib`

**Files:**
- Modify: `_lib/review_debt_checker.py:37`（追加模式，紧随 `_TODO_PATTERN`）
- Modify: `skills/rdd-doctor/scripts/checks/review_debt_check.py:41,44-46`
- Test: `tests/unit/test_review_debt_checker.py`

- [x] **Step 1: Write the failing test**

```python
# tests/unit/test_review_debt_checker.py（追加）
def test_ticketed_todo_is_exempt_and_pattern_is_single_source():
    import datetime, pathlib, sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from _lib.review_debt_checker import _TICKETED_PATTERN, check_review_debt_recorded

    assert _TICKETED_PATTERN.search("TODO(RDDF-1): later")
    root = pathlib.Path(__file__).resolve().parents[2]
    v = check_review_debt_recorded(
        project_root=str(root / "tests"),          # 含 ticket 的 fixture 目录
        change_name="ticket-exempt",
        execute_finished_at=datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc),
    )
    assert "TODO(RDDF-1)" not in "".join(f"{p}:{n}" for p, n in v.new_todos)
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_review_debt_checker.py::test_ticketed_todo_is_exempt_and_pattern_is_single_source -q`
Expected: FAIL — `ImportError: cannot import name '_TICKETED_PATTERN'`

- [x] **Step 3: Write minimal implementation**

```python
# _lib/review_debt_checker.py，紧随 :37 的 _TODO_PATTERN
_TICKETED_PATTERN = re.compile(
    r"\b(?:TODO|FIXME|HACK|WORKAROUND)\s*\(\s*[a-zA-Z][\w-]*-\d+\s*\)"
)
```

```python
# skills/rdd-doctor/scripts/checks/review_debt_check.py:41 起
from _lib.review_debt_checker import _TICKETED_PATTERN, _TODO_PATTERN  # noqa: E402
# 删除本地 :44-46 的 _TICKETED_PATTERN 重复定义
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_review_debt_checker.py -q && python3 -m pytest tests/unit -k review_debt -q`
Expected: PASS（含 doctor 侧既有断言不回归）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: 双根 + diff 限定的扫描

**Files:**
- Modify: `_lib/review_debt_checker.py:62-121`
- Test: `tests/unit/test_review_debt_checker.py`

- [x] **Step 1: Write the failing test**

```python
def test_recursive_scan_finds_nested_and_respects_diff_base(tmp_path):
    import datetime, subprocess
    from _lib.review_debt_checker import check_review_debt_recorded
    nested = tmp_path / "_lib" / "mod.py"
    nested.parent.mkdir(parents=True)
    nested.write_text("x = 1  # TODO: nested marker\n", encoding="utf-8")
    other = tmp_path / "skills" / "other.sh"
    other.parent.mkdir(parents=True)
    other.write_text("# TODO: someone else's marker\n", encoding="utf-8")
    now = datetime.datetime.now(datetime.timezone.utc)
    kw = dict(change_name="t2", execute_finished_at=now, debt_root=str(tmp_path))

    recursive = check_review_debt_recorded(str(tmp_path), **kw)          # 无 diff_base
    assert recursive.found_count == 2, recursive.found_count
    assert "未做 diff" in recursive.reason                              # 必须不静默

    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "base"], check=True)
    other.write_text("# TODO: someone else's marker\n# FIXME: touched\n", encoding="utf-8")
    scoped = check_review_debt_recorded(str(tmp_path), diff_base="HEAD", **kw)
    assert [p for p, _ in scoped.new_todos] == ["skills/other.sh"], scoped.new_todos
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_review_debt_checker.py::test_recursive_scan_finds_nested_and_respects_diff_base -q`
Expected: FAIL — `TypeError: check_review_debt_recorded() got an unexpected keyword argument 'scan_root'`（或 `found_count == 0`）

- [x] **Step 3: Write minimal implementation**

```python
def check_review_debt_recorded(
    project_root: str,
    change_name: str,
    execute_finished_at: datetime,
    *,
    scan_root: "str | None" = None,
    debt_root: "str | None" = None,
    diff_base: "str | None" = None,
) -> ReviewDebtVerdict:
    ...
    scan_path = Path(scan_root or project_root).resolve()
    improvements_dir = (Path(debt_root or project_root).resolve() / ".rddf" / "improvements")
    ...
    if diff_base:
        candidates = _git_touched_files(scan_path, diff_base)   # diff --name-only + ls-files --others
    else:
        candidates = [p for ext in SUPPORTED_LANG_EXTENSIONS for p in scan_path.rglob(f"*{ext}")]
    ...
    for rel in candidates:
        line_hits = [(ln, l) for ln, l in enumerate(text.splitlines(), 1) if _TODO_PATTERN.search(l)]
        new_todos += [(rel, ln) for ln, l in line_hits if not _TICKETED_PATTERN.search(l)]
```

`reason` 在无 `diff_base` 时以 `未做 diff，可能计入他人债务` 开头；跳过 `.rddf/`、`node_modules/`、`*.egg-info/`。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_review_debt_checker.py -q`
Expected: PASS（旧 5 处位置参数调用仍绿）

- [x] **Step 5: Defer commit**

---

### Task 3: P2.5 接线（阻断 / skip / 审计 / 时间源）

**Files:**
- Modify: `skills/rdd-builder/scripts/phase2_5_review.sh`（在 `:93` 的 `echo "1) merge  2) revise..."` 之前插入）
- Test: `tests/integration/test_ship_review_phase25_helper.bats`

- [x] **Step 1: Write the failing test**

```bash
# tests/integration/test_ship_review_phase25_helper.bats（新 case）
@test "phase2_5: blocks (exit 6) on unregistered bare TODO" {
    TMP="$(mktemp -d)"; git -C "$TMP" init -q
    mkdir -p "$TMP/openspec/changes/t3" "$TMP/.rddf/improvements" "$TMP/_lib"
    echo 'x = 1  # TODO: leftover' > "$TMP/_lib/m.py"
    run env PROJECT_ROOT="$TMP" CHANGE_NAME=t3 AUTO_APPROVE=1 \
        bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" t3
    [ "$status" -eq 6 ]
    [[ "$output" == *"cleanup-t3-debt.md"* ]]
}

@test "phase2_5: structural guard — the checker must be called from P2.5" {
    run grep -q "check_review_debt_recorded" "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh"
    [ "$status" -eq 0 ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_ship_review_phase25_helper.bats`
Expected: 第一条 FAIL（`status` 为 0，门不存在）；第二条 FAIL（grep 无命中）

- [x] **Step 3: Write minimal implementation**

```bash
# --- Review-debt gate (ADR-0014), BEFORE the 4-option HARD pause ---
_debt_reason=$(
  PROJECT_ROOT="$PROJECT_ROOT" PKG_ROOT="$PKG_ROOT" CHANGE_NAME="$CHANGE_NAME" \
  python3 - <<'PY'
import json, os, subprocess, sys, datetime
from pathlib import Path
sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.review_debt_checker import check_review_debt_recorded
root = os.environ["PROJECT_ROOT"]; name = os.environ["CHANGE_NAME"]
from _lib.worktree_paths import authoritative_root
scan = authoritative_root(root, name)
ts = datetime.datetime.fromtimestamp(
    Path(scan).stat().st_mtime, tz=datetime.timezone.utc)     # 回落值，见 design D-4
hf = Path(root) / ".rddf" / "state" / "builder" / f"{name}.json"
if hf.is_file():
    sha = (json.loads(hf.read_text()).get("execution_mode_decision") or {}).get("branch_base_sha")
    if sha:
        r = subprocess.run(["git", "-C", scan, "show", "-s", "--format=%cI", sha],
                           capture_output=True, text=True)
        if r.returncode == 0:
            ts = datetime.datetime.fromisoformat(r.stdout.strip())
v = check_review_debt_recorded(root, name, ts, scan_root=scan, debt_root=root,
                               diff_base="HEAD")
print(f"{v.found_count}\t{v.persisted}\t{v.reason}", file=sys.stderr)
sys.exit(0 if (v.persisted or v.found_count == 0) else 1)
PY
) || {
  if [ "${SKIP_REVIEW_DEBT:-no}" = "yes" ]; then
      [ -n "${SKIP_REVIEW_DEBT_REASON:-}" ] || { echo "❌ SKIP_REVIEW_DEBT 需配 SKIP_REVIEW_DEBT_REASON" >&2; exit 6; }
      source "$PKG_ROOT/_lib/bypass_audit.sh"
      audit_bypass_log "SKIP_REVIEW_DEBT" "$SKIP_REVIEW_DEBT_REASON" "" "phase2.5-review" || true
      echo "⚠️  review-debt gate bypassed (audited)" >&2
  else
      echo "❌ 遗留 TODO 未登记 ⇒ 落 .rddf/improvements/${CHANGE_NAME}-debt.md 或设 SKIP_REVIEW_DEBT(+REASON)" >&2
      exit 6
  fi
}
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_ship_review_phase25_helper.bats`
Expected: PASS（两条都绿）

- [x] **Step 5: Defer commit**

---

### Task 4: 放行矩阵与判别力

**Files:**
- Modify: `tests/integration/test_ship_review_phase25_helper.bats`
- Test: 同文件

- [x] **Step 1: Write the failing test**

```bash
@test "phase2_5: ticketed TODO passes; fresh debt file passes; stale debt file still blocks" {
    mk() { T="$(mktemp -d)"; git -C "$T" init -q; mkdir -p "$T/openspec/changes/t4" "$T/.rddf/improvements" "$T/_lib"; }
    mk; echo 'x  # TODO(RDDF-1): tracked' > "$T/_lib/m.py"
    run env PROJECT_ROOT="$T" AUTO_APPROVE=1 bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" t4
    [ "$status" -ne 6 ]
    mk; echo 'x  # TODO: bare' > "$T/_lib/m.py"; : > "$T/.rddf/improvements/cleanup-t4-debt.md"
    run env PROJECT_ROOT="$T" AUTO_APPROVE=1 bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" t4
    [ "$status" -ne 6 ]
    mk; echo 'x  # TODO: bare' > "$T/_lib/m.py"; : > "$T/.rddf/improvements/cleanup-t4-debt.md"
    touch -d "2000-01-01" "$T/.rddf/improvements/cleanup-t4-debt.md"
    run env PROJECT_ROOT="$T" AUTO_APPROVE=1 bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" t4
    [ "$status" -eq 6 ]                                   # Scenario E 不回归
}

@test "phase2_5: skip requires a reason and writes the bypass audit line" {
    T="$(mktemp -d)"; git -C "$T" init -q
    mkdir -p "$T/openspec/changes/t5" "$T/.rddf/improvements" "$T/_lib" "$T/.rddf/state"
    echo 'x  # TODO: bare' > "$T/_lib/m.py"
    run env PROJECT_ROOT="$T" AUTO_APPROVE=1 SKIP_REVIEW_DEBT=yes \
        bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" t5
    [ "$status" -eq 6 ]                                   # 无理由 ⇒ fail closed
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_ship_review_phase25_helper.bats`
Expected: 新 case FAIL（stale debt 那条当前会放行 / 无理由 skip 当前不阻断）

- [x] **Step 3: Write minimal implementation**

补齐 Task 3 代码里的两处：stale debt 判定已由 `check_review_debt_recorded` 的 mtime 比较承担（确认传入的
`ts` 为 **aware** datetime，否则 `:134-135` 比较会 `TypeError`）；无理由 skip 的 `exit 6` 分支已在 Task 3 Step 3 给出。
额外加一条回归断言用的 guard（防复活退役函数）：

```bash
# 同文件末尾
@test "the retired gate.py check must not be revived by this change" {
    run grep -rn "_check_review_debt_recorded" "$REPO_ROOT/skills/rdd-builder" "$REPO_ROOT/_lib/review_debt_checker.py"
    [ "$status" -ne 0 ]
}
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_ship_review_phase25_helper.bats`
Expected: PASS（全部 case）

- [x] **Step 5: Defer commit**

---

### Task 5: 文档落点与全量门

**Files:**
- Modify: `skills/rdd-builder/SKILL.md`（P2.5 段落；该文件现 `grep phase2_5` 零命中）
- Modify: `.rddf/plans/wire-review-debt-gate-phase25.md`（本文件的实测数字）

- [x] **Step 1: Write the failing test**

```bash
@test "P2.5 exit code 6 and skip vars are documented" {
    run grep -c "exit 6\|SKIP_REVIEW_DEBT" "$REPO_ROOT/skills/rdd-builder/SKILL.md"
    [ "$output" -ge 2 ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_ship_review_phase25_helper.bats`
Expected: FAIL（输出 `0`）

- [x] **Step 3: Write minimal implementation**

在 `skills/rdd-builder/SKILL.md` 的 P2.5 小节加：

```markdown
**退出码**：`0` 正常 / `2` 参数或读取失败 / **`6` 遗留 TODO 未登记（ADR-0014）**。
`6` 的出路只有两条：落 `.rddf/improvements/<change>-debt.md`，或设
`SKIP_REVIEW_DEBT=yes` **且** `SKIP_REVIEW_DEBT_REASON=...`（缺一仍阻断，且写 bypass 审计）。
```

并把本仓实测的 `found_count` 数字（improvement AC-5 要求）记进本 Step 下方的实施记录。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_ship_review_phase25_helper.bats && ./test.sh --gates`
Expected: PASS（gates 含 ruff + mypy strict 对新 kwargs 的标注检查）

- [x] **Step 5: Defer commit**

---

## 实施勘误（2026-12-21，验收后补记）

本 plan 正文里的**退出码 `6`** 共 9 处（含 `:324` 那条 `grep -c "exit 6\|SKIP_REVIEW_DEBT"` 断言），
**保留原样不改写**——它是执行时的历史意图。实况如下：

- 实现采用 **`exit 8`**。依据 `skills/rdd-builder/SKILL.md:510` 的既有退出码表
  （`6` = deps gate、`7` = archive gate），取 6 会造成同一张表里 6 双语义。
- 因此 Step 5 的文档断言实际形态是 `grep -q "8 (review-debt gate"` + `SKIP_REVIEW_DEBT=yes` +
  `SKIP_REVIEW_DEBT_REASON` + `cleanup-<change>-debt.md` 四条（见
  `tests/integration/test_ship_review_phase25_helper.bats` 的 `P2.5 exit code 8 …` case，现绿）。
- 同理 Step 1 里 `AUTO_APPROVE=1` 的写法在实测中无效（脚本 `:25-31` 无条件重置为 0），
  实际入口用 `--auto-approve`。
- 若按本 plan 重跑，请以 `openspec/changes/wire-review-debt-gate-phase25/{proposal,design,specs}`
  的修订后文本为准（verifier loop-2 前已完成）。

## 实施记录（执行时填写）

- 本仓实测：`check_review_debt_recorded(project_root=主仓, change=本 change, ts=2020-01-01)`
  的 `found_count` = **38**；分布 = 测试夹具 19（`tests/unit/test_review_debt_checker.py`）
  + doctor 词表 9 + checker 自身 8 + P2.5 文案 2 ⇒ **全部是词表/夹具，无一条真实待办**。
  已按 ADR-0014 落 `.rddf/improvements/cleanup-wire-review-debt-gate-phase25-debt.md`，
  门转为 `found=38 recorded=True` 放行（真跑 `phase2_5_review.sh --auto-approve` ⇒ STATUS=0）。
- 判别力证据：把 `phase2_5_review.sh` 里的 `check_review_debt_recorded` 改名后重跑 bats ⇒
  第 6 条结构断言转红，且第 2、3 条行为用例同时转红（NameError 落到阻断路径）；还原后 8/8 绿。
- **退出码更正**：原计划用 `6`，实测 `skills/rdd-builder/SKILL.md` 的退出码表里 `6` 已被
  deps gate 占用 ⇒ 本门改用 **8**，脚本 / bats / SKILL.md 三处同步。
- **实施中发现的设计缺口**（不在本 change 修，已登记 noted feedback）：债务门缺 doctor
  `review-debt` 那套豁免策略（`tests/**`、`_VOCABULARY_FILES`、`<TODO>` 占位符），
  导致「触碰检测器自身或其夹具的 change 会被自己的词表卡住」——本 change 即现场重现。
- `./test.sh --gates`（worktree 内）全绿；`openspec validate --all` 175 项 0 ERROR；
  `bats tests/integration/test_ship_review_phase25_helper.bats` 8/8。
- `./test.sh --full --regression`：见提交后的归档前记录（archive 阶段执行）。

## 自检结论（写完 plan 后）

- Spec 覆盖：8 条 AC 中 7 条由 Task 1-5 承接；**AC-7（`_lib/gate.py` 的 grep 为空）显式让渡**给
  `retire-gate-mechanism-registry`，本 plan 以 Task 4 的「不得复活」断言替代。
- 占位符：无 TBD/TODO 式步骤；所有 Step 3 给出可粘贴代码。
- 签名一致性：`scan_root` / `debt_root` / `diff_base` 三个 kwargs 在 Task 2 定义、Task 3 使用，同名。
