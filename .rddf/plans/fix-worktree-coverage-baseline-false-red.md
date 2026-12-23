# fix-worktree-coverage-baseline-false-red Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the per-file coverage ratchet gate advisory inside a linked worktree (when `CI` is unset) so `./test.sh --full --regression` can pass in worktree mode, while keeping the gate strict for the main repo / CI / submodules / git-unavailable.

**Architecture:** Add a pure predicate `_is_linked_worktree(root: Path) -> bool` in `tests/scripts/check_coverage_baseline.py` (same semantics as `_lib/cli/__main__.py::_is_in_worktree`, with the submodule short-circuit via `--show-superproject-working-tree`; git unavailable/error ⇒ `False`). In `main()`, before `check()`, when the predicate is True and `CI` is unset, print a fixed stderr notice token and return 0. Everything else is unchanged (fail-closed). Guard with unit tests (monkeypatched predicate + a real `git worktree add` fixture) and sync one sentence into `AGENTS.md`.

**Tech Stack:** Python 3.12, pytest, git.

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `tests/scripts/check_coverage_baseline.py` | `_is_linked_worktree(root)` + advisory branch in `main()` |

### Tests / Docs

| File | Responsibility |
|---|---|
| `tests/unit/test_coverage_baseline_gate.py` | advisory / strict / real-worktree fixture tests |
| `AGENTS.md` | one sentence under「Archive 前全量回归门（MANDATORY）」 |

---

### Task 1: `check_coverage_baseline.py` — linked-worktree advisory branch

**Files:**
- Modify: `tests/scripts/check_coverage_baseline.py`

- [x] **Step 1: Write the failing test** (Task 2 covers the test code; the advisory tests fail until `_is_linked_worktree` + the `main()` branch exist)

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_coverage_baseline_gate.py -q`
Expected: FAIL (`AttributeError: module ... has no attribute '_is_linked_worktree'`)

- [x] **Step 3: Write minimal implementation**

Add to `tests/scripts/check_coverage_baseline.py`:

```python
import subprocess

WORKTREE_NOTICE = (
    "⚠️ coverage baseline gate: linked worktree — ratchet not verified here "
    "(run ./test.sh --python in the main repo)"
)


def _abs_git_path(root: Path, out: str) -> str:
    p = Path(out.strip())
    if not p.is_absolute():
        p = root / p
    return os.path.abspath(str(p))


def _is_linked_worktree(root: Path) -> bool:
    """Same predicate as `_lib/cli/__main__.py::_is_in_worktree`.

    Submodule short-circuit (ADR-0033): `--show-superproject-working-tree`
    non-empty ⇒ not a linked worktree (strict). git unavailable / non-zero
    exit / any error ⇒ False (strict, fail-closed).
    """
    try:
        r_super = subprocess.run(
            ["git", "rev-parse", "--show-superproject-working-tree"],
            cwd=root, capture_output=True, text=True, timeout=10,
        )
        if r_super.returncode == 0 and r_super.stdout.strip():
            return False
        common = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=root, capture_output=True, text=True, timeout=10,
        )
        git_dir = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            cwd=root, capture_output=True, text=True, timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return False
    if common.returncode != 0 or git_dir.returncode != 0:
        return False
    return _abs_git_path(root, common.stdout) != _abs_git_path(root, git_dir.stdout)
```

In `main()`, after the `--single-step` early return:

```python
    if _is_linked_worktree(Path(args.root)) and not os.environ.get("CI"):
        print(WORKTREE_NOTICE, file=sys.stderr)
        return 0
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_coverage_baseline_gate.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: `tests/unit/test_coverage_baseline_gate.py` — guard tests

**Files:**
- Modify: `tests/unit/test_coverage_baseline_gate.py`

- [x] **Step 1: Add tests**

```python
def test_linked_worktree_advisory_exits_0_with_notice(tmp_path, monkeypatch, capsys):
    cov, led = _setup(tmp_path, {"_lib/a.py": 10.0}, ["_lib/a.py\t50.0"])
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: True)
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main(["--coverage", str(cov), "--ledger", str(led), "--root", str(tmp_path)])
    err = capsys.readouterr().err
    assert rc == 0
    assert "linked worktree" in err
    assert "ratchet not verified here" in err


def test_linked_worktree_ci_still_strict(tmp_path, monkeypatch, capsys):
    cov, led = _setup(tmp_path, {"_lib/a.py": 10.0}, ["_lib/a.py\t50.0"])
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: True)
    monkeypatch.setenv("CI", "1")
    rc = ccb.main(["--coverage", str(cov), "--ledger", str(led), "--root", str(tmp_path)])
    assert rc == 1
    assert "below floor" in capsys.readouterr().out


def test_main_repo_below_floor_still_strict(tmp_path, monkeypatch, capsys):
    cov, led = _setup(tmp_path, {"_lib/a.py": 10.0}, ["_lib/a.py\t50.0"])
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: False)
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main(["--coverage", str(cov), "--ledger", str(led), "--root", str(tmp_path)])
    assert rc == 1


def test_main_repo_missing_coverage_still_strict(tmp_path, monkeypatch):
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: False)
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main(["--coverage", str(tmp_path / "nope.json"),
                   "--ledger", str(tmp_path / "led.txt"), "--root", str(tmp_path)])
    assert rc == 1


def test_git_unavailable_is_strict(tmp_path, monkeypatch):
    def _boom(*a, **kw):
        raise FileNotFoundError("git")
    monkeypatch.setattr(ccb.subprocess, "run", _boom)
    assert ccb._is_linked_worktree(tmp_path) is False


def test_real_git_worktree_is_advisory(tmp_path, monkeypatch, capsys):
    main = tmp_path / "main"
    main.mkdir()
    def git(*args, cwd=main):
        return subprocess.run(
            ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
            cwd=cwd, capture_output=True, text=True, check=True,
        )
    git("init", "-q")
    (main / "a.py").write_text("x = 1\n")
    git("add", "a.py")
    git("commit", "-qm", "init")
    wt = tmp_path / "wt"
    git("worktree", "add", "-q", str(wt), "-b", "wt-branch")
    # ledger + below-floor coverage.json inside the worktree
    (wt / "_lib").mkdir()
    (wt / "_lib" / "a.py").write_text("x = 1\n")
    (wt / "coverage.json").write_text(json.dumps(
        {"files": {"_lib/a.py": {"summary": {"percent_covered": 10.0}}}}))
    (wt / "led.txt").write_text("_lib/a.py\t50.0\n")
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main(["--coverage", str(wt / "coverage.json"),
                   "--ledger", str(wt / "led.txt"), "--root", str(wt)])
    err = capsys.readouterr().err
    assert rc == 0
    assert "linked worktree" in err
    assert "ratchet not verified here" in err
```

- [x] **Step 2: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_coverage_baseline_gate.py -q`
Expected: PASS

- [x] **Step 3: Verify the guard can go red**

Temporarily disable the advisory branch (or make `_is_linked_worktree` return False) ⇒ `test_linked_worktree_advisory_exits_0_with_notice` + `test_real_git_worktree_is_advisory` must fail. Restore.

- [x] **Step 4: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 3: `AGENTS.md` — one sentence

**Files:**
- Modify: `AGENTS.md`（「Archive 前全量回归门（MANDATORY）」段）

- [x] **Step 1: Add the sentence** (bullet list of the section)

`- **worktree 模式**：linked worktree 下 coverage baseline gate 为 advisory（stderr 提示 `linked worktree` / `ratchet not verified here`）；棘轮由主仓 / CI 验证（`CI` 存在时 worktree 也严格）。`

- [x] **Step 2: Verify** (`grep -n "linked worktree" AGENTS.md`)

- [x] **Step 3: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 4: Gates + snapshot check

**Files:**
- Verify: `tests/scripts/check_coverage_baseline.py`, `AGENTS.md`

- [x] **Step 1: Run gates**

Run: `python3 -m pytest tests/unit/test_coverage_baseline_gate.py -q && ./test.sh --gates`
Expected: ALL PASSED

- [x] **Step 2: `KNOWN_COVERAGE.txt` untouched**

Run: `git diff --stat master -- tests/KNOWN_COVERAGE.txt`
Expected: empty

- [x] **Step 3: Corpus snapshot check**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q`
Expected: 2 passed (improvement text unchanged)

- [x] **Step 4: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。
