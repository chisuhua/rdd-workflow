# fix-archive-warning-signal-truth Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 归档门两条非阻断 warning 不再说谎/自相矛盾 —— ① `change_alignment` 的 skipped 提示**如实**按缺失输入（`design.md` / `tasks.md`）与检查名分列，不再输出合并文案「引用为空（missing design.md / tasks.md）」；② `verifier contract` 在读不到 `iteration.json::changes[].verification` 时**回退读 verdict cache**（与 AC 归档门同一判据：`codebase_commit == 分支 tip` + `validate_cache_for_archive` 完整性 + 无 failed AC，**不用** `ac_fingerprint`），fresh 完整 ⇒ `READY`；否则维持 `verification missing:` 稳定 token。

**Architecture:** 两处都是**读侧**修 —— `_lib/cli/archive_alignment_cmd.py`（skipped 提示按 `检查名 → 缺失输入` 映射分组）与 `_lib/verifier/archive_gate.py::check_archive_readiness`（`verification is None` 分支加 cache 回退 helper）。不改 `ChangeAlignmentReport.detail` 结构、不改 4 个 check 的返回签名、不改 `iteration.json` schema、不新增写入口；`archive.sh:751` 的 legacy fallback 子串判定（`*"verification missing"*`）保持不动。

**Tech Stack:** Python 3.11+ stdlib only；bats 用于 exit-code 矩阵与 worktree 双路径集成测试。

**Boundary contract (ADR-0068 D3 / ADR-0035 / ADR-0034):**
- skipped 语义不变：missing 输入仍 `severity="skipped"`（进 `detail` + `warnings`，`STRICT_CHANGE_GATE=yes` 下进 `failed_checks` 并阻断）；只改**提示文案**。
- contract 回退判据**唯一**：`codebase_commit == openspec/<change> 分支 tip` + `validate_cache_for_archive(...)["complete"]` + `not cache_has_failed_ac(...)`；**复用** `_lib/verifier/cache.py` 与 `_lib/cli/rdd_verify_cmd.py::validate_cache_for_archive`，**不新造判据**；**不用** `ac_fingerprint`。
- 失败路径 `reason` 保留 `verification missing:` 前缀（`archive.sh:751` 依赖）；严格模式（`RDDF_REQUIRE_VERIFIER_CONTRACT=yes`）无 fresh 完整 cache 仍阻断。
- **不改** `design.md` 缺失的 skipped 语义/等级（方案 β 不在本稿）；**不改** `change_alignment` 判据；**不改** `iteration.json` schema；**不新增** `verification` 第二写入口；不在 `archive_gate.py` 写第四套 cache 判定。

**Plan verification:**
- TDD：每 Task 先写失败测试 → 跑（红）→ 实现 → 跑（绿）；
- 收口：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；语料快照按最后归档者约定（本 change 是单发，按 AC 刷新规则：改 improvement 正文已随 planner commit 刷新，归档 commit 按既有惯例刷新）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/cli/archive_alignment_cmd.py` | skipped 提示改为「缺失输入 ⇒ 检查名列表」分组（`检查名 → 缺失输入` 映射）；保留 「引用为空」 前缀 token，**不再**输出合并文案 `missing design.md / tasks.md` |
| `_lib/verifier/archive_gate.py` | `check_archive_readiness` 的 `verification is None` 分支改调 `_cache_fallback_readiness(gate_root, state_root, change_name)`（cache 回退 + 判据） |
| `openspec/changes/fix-archive-warning-signal-truth/specs/archive-gate-verification/spec.md` | **手写** ADDED requirement（contract 回退判据；`modified align-gate-at-archive` 的 delta 已由 P0 生成） |
| `_lib/archive.sh` | **不改**（:751 子串判定保持） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_align_gate_at_archive.py` | 更新 skipped 提示断言（AC-1）+ 三个 fixture（A 无 skipped / B 缺 design.md / C 缺 tasks.md） |
| `tests/integration/test_archive_alignment_gate.bats` | 更新 `引用为空` 断言（AC-1/AC-4：不再有合并文案，含 `design.md`） |
| `tests/unit/test_archive_gate_verifier.py` | 新增 cache 回退单测（AC-2 / AC-2b / AC-5 双路径 / AC-3 的 python 层矩阵） |
| `tests/integration/test_archive_gate_cache_fallback.bats`（新） | AC-3 四格 exit code 矩阵（经真实 `verifier_contract_check`）+ worktree 双路径 + `rdd-quick` closeout 回归 |

---

### Task 1: alignment skipped 提示如实分列（AC-1）

**Files:**
- Modify: `_lib/cli/archive_alignment_cmd.py`
- Test: `tests/unit/test_align_gate_at_archive.py`、`tests/integration/test_archive_alignment_gate.bats`

- [x] **Step 1: Write the failing test** — 在 `tests/unit/test_align_gate_at_archive.py` 更新 `test_alignment_helper_prints_citation_empty` 并新增两个 fixture 测试（`_change_root(tmp_path)` 造缺 design.md 的 change；需要时补 `design.md` / `tasks.md`）：

```python
_MISSING_LABELED = {"change_adr_refs_valid", "change_no_contradiction",
                    "adr_verification_mapping"}


def test_alignment_helper_names_missing_design_md_only(tmp_path, capsys, monkeypatch):
    from _lib.cli.archive_alignment_cmd import run_alignment_gate

    monkeypatch.delenv("STRICT_CHANGE_GATE", raising=False)
    _change_root(tmp_path)  # design.md 缺、tasks.md 在
    rc = run_alignment_gate(str(tmp_path), "ch-x")
    err = capsys.readouterr().err
    assert rc == 0
    assert "引用为空" in err
    assert "design.md" in err
    assert "tasks.md" not in err            # 只缺 design.md ⇒ 不得提 tasks.md
    assert "missing design.md / tasks.md" not in err  # 合并文案已废止
    for name in _MISSING_LABELED:
        assert name in err


def test_alignment_helper_names_missing_tasks_md(tmp_path, capsys, monkeypatch):
    from _lib.cli.archive_alignment_cmd import run_alignment_gate

    monkeypatch.delenv("STRICT_CHANGE_GATE", raising=False)
    _change_root(tmp_path, design="# 设计\n")
    (tmp_path / "openspec" / "changes" / "ch-x" / "tasks.md").unlink()
    rc = run_alignment_gate(str(tmp_path), "ch-x")
    err = capsys.readouterr().err
    assert rc == 0
    assert "tasks.md" in err
    assert "change_task_traceability" in err
    assert "missing design.md / tasks.md" not in err


def test_alignment_helper_no_skipped_line_when_inputs_present(tmp_path, capsys, monkeypatch):
    from _lib.cli.archive_alignment_cmd import run_alignment_gate

    monkeypatch.delenv("STRICT_CHANGE_GATE", raising=False)
    _change_root(tmp_path, design="# 设计（无 ADR 引用）\n")
    rc = run_alignment_gate(str(tmp_path), "ch-x")
    err = capsys.readouterr().err
    assert rc == 0
    assert "skipped" not in err
```

  更新 `test_alignment_helper_prints_citation_empty`（保留 `引用为空` + strict 断言），并改 `tests/integration/test_archive_alignment_gate.bats` 的第一条测试：

```bash
@test "alignment-gate: missing design.md is a skipped warning (default) + 引用为空（分列）" {
  SKIP_AC_VERIFICATION=yes run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"引用为空"* ]]
  [[ "$output" == *"design.md"* ]]
  [[ "$output" != *"missing design.md / tasks.md"* ]]
}
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_align_gate_at_archive.py -q -k "missing_design or missing_tasks or no_skipped"` ⇒ 红（旧文案）。
- [x] **Step 3: Write minimal implementation** — `_lib/cli/archive_alignment_cmd.py`：

```python
#: Which input file makes each change-alignment check skip (single mapping
#: point in the CLI — do NOT change the check return signatures).
_MISSING_INPUT_BY_CHECK: dict[str, str] = {
    "change_adr_refs_valid": "design.md",
    "change_no_contradiction": "design.md",
    "change_task_traceability": "tasks.md",
    "adr_verification_mapping": "design.md",
}


def _skipped_notice(skipped: list[str]) -> str:
    by_input: dict[str, list[str]] = {}
    for name in skipped:
        by_input.setdefault(_MISSING_INPUT_BY_CHECK.get(name, "?"), []).append(name)
    parts = [
        f"missing {missing} ⇒ skipped: {', '.join(names)}"
        for missing, names in by_input.items()
    ]
    return "⚠️  change_alignment: 引用为空（" + "；".join(parts) + "）"
```

  把 `run_alignment_gate` 里的 `print("⚠️  change_alignment: 引用为空（missing design.md / tasks.md）— " + ", ".join(skipped), file=sys.stderr)` 换成 `print(_skipped_notice(skipped), file=sys.stderr)`。
- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ 全绿；`python3 -m pytest tests/unit/test_align_gate_at_archive.py -q` ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 2: contract 门 cache 回退（AC-2 / AC-2b）

**Files:**
- Modify: `_lib/verifier/archive_gate.py`
- Test: `tests/unit/test_archive_gate_verifier.py`

- [x] **Step 1: Write the failing test** — 追加到 `tests/unit/test_archive_gate_verifier.py`（复用该文件既有 `_commit_branch` / `_setup_state_with_verification`；另需写 proposal.md 供 `validate_cache_for_archive` 解析 AC）：

```python
def _write_proposal(tmp_path: Path, name: str, n_acs: int = 1) -> None:
    d = tmp_path / "openspec" / "changes" / name
    d.mkdir(parents=True, exist_ok=True)
    lines = ["## Acceptance", ""] + [f"- [ ] AC-{i}: works" for i in range(1, n_acs + 1)]
    (d / "proposal.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_cache(tmp_path: Path, name: str, sha: str, verdicts: list) -> None:
    from _lib.verifier.cache import verdict_cache
    verdict_cache(tmp_path, name, sha, verdicts, ran_by="rdd-verifier",
                  verification_state="passed" if all(v["status"] == "pass" for v in verdicts) else "failed",
                  failed_acs=[v["ac_id"] for v in verdicts if v["status"] == "fail"])


def test_contract_falls_back_to_fresh_complete_cache(tmp_path):
    sha = _commit_branch(tmp_path, "ch-x")
    _setup_state_with_verification(tmp_path, {"name": "ch-x", "status": "in_worktree",
                                               "tasks_done": 1, "tasks_total": 1})  # verification: (None)
    _write_proposal(tmp_path, "ch-x", 2)
    _write_cache(tmp_path, "ch-x", sha, [
        {"ac_id": "AC-1", "status": "pass"}, {"ac_id": "AC-2", "status": "pass"}])
    result = check_archive_readiness(tmp_path, "ch-x")
    assert result["ready"] is True, result
    assert result["verdict_sha"] == sha
    assert "rdd-verifier not run" not in result["reason"]


def test_contract_fallback_rejects_stale_cache(tmp_path):
    _commit_branch(tmp_path, "ch-x")
    _setup_state_with_verification(tmp_path, {"name": "ch-x", "status": "in_worktree"})
    _write_proposal(tmp_path, "ch-x", 1)
    _write_cache(tmp_path, "ch-x", "0" * 40, [{"ac_id": "AC-1", "status": "pass"}])
    result = check_archive_readiness(tmp_path, "ch-x")
    assert result["ready"] is False
    assert "missing" in result["reason"].lower()


def test_contract_fallback_rejects_incomplete_cache(tmp_path):
    sha = _commit_branch(tmp_path, "ch-x")
    _setup_state_with_verification(tmp_path, {"name": "ch-x", "status": "in_worktree"})
    _write_proposal(tmp_path, "ch-x", 2)   # 2 AC
    _write_cache(tmp_path, "ch-x", sha, [{"ac_id": "AC-1", "status": "pass"}])  # 1 verdict
    result = check_archive_readiness(tmp_path, "ch-x")
    assert result["ready"] is False
    assert "missing" in result["reason"].lower()


def test_contract_fallback_rejects_failed_cache(tmp_path):
    sha = _commit_branch(tmp_path, "ch-x")
    _setup_state_with_verification(tmp_path, {"name": "ch-x", "status": "in_worktree"})
    _write_proposal(tmp_path, "ch-x", 1)
    _write_cache(tmp_path, "ch-x", sha, [{"ac_id": "AC-1", "status": "fail"}])
    result = check_archive_readiness(tmp_path, "ch-x")
    assert result["ready"] is False
    assert result["cache_failed"] is True or "failed" in result["reason"].lower()


def test_contract_fallback_worktree_dual_root(tmp_path):
    """gate root (worktree) 无 cache、cache 只在 canonical state root ⇒ 仍命中。"""
    state = tmp_path / "main"
    gate = tmp_path / "wt"
    state.mkdir(); gate.mkdir()
    sha = _commit_branch(state, "ch-x")
    _setup_state_with_verification(state, {"name": "ch-x", "status": "in_worktree"})
    _write_proposal(gate, "ch-x", 1)
    _write_cache(state, "ch-x", sha, [{"ac_id": "AC-1", "status": "pass"}])
    result = check_archive_readiness(gate, "ch-x", state_root=state)
    assert result["ready"] is True, result
    assert result["cache_root"] == str(state)
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_archive_gate_verifier.py -q -k fallback` ⇒ 红（`verification missing: rdd-verifier not run`）。
- [x] **Step 3: Write minimal implementation** — `_lib/verifier/archive_gate.py`：在 `check_archive_readiness` 的 `if verification is None:` 分支改调新 helper：

```python
    verification = find_change_verification(registry_root, change_name)
    if verification is None:
        return _cache_fallback_readiness(gate_root, resolved_state_root, change_name)
```

  并在同文件新增 helper（**判据唯一**：branch tip + `validate_cache_for_archive` 完整性 + 无 failed AC；**不用** `ac_fingerprint`；失败 reason 保留 `verification missing:` 前缀）：

```python
def _cache_fallback_readiness(gate_root: Path, state_root: Path,
                              change_name: str) -> dict:
    """Registry has no verification record ⇒ fall back to the verdict cache.

    Criterion is the SAME as the AC archive gate (do not invent a 4th one):
      1. the implementation branch tip resolves and equals the cache's
         ``codebase_commit``;
      2. ``validate_cache_for_archive`` reports complete (verdict matches the
         proposal's AC list);
      3. the cache has no failed AC.
    ``ac_fingerprint`` is NOT compared (the AC gate does not compare it).
    Failure keeps the stable ``verification missing:`` prefix (archive.sh:751
    branches on that substring).
    """
    from _lib.cli.rdd_verify_cmd import validate_cache_for_archive

    def _missing(reason: str, *, cache_present: bool = False,
                 cache_root=None) -> dict:
        return {"ready": False,
                "reason": f"verification missing: {reason}",
                "verification_state": None, "verdict_sha": None,
                "archive_ready": False, "cache_present": cache_present,
                "cache_failed": False,
                "cache_root": str(cache_root) if cache_root else None}

    branch_tip = _resolve_anchor(gate_root, state_root, change_name)
    if branch_tip is None:
        return _missing("openspec/<change> branch missing (no registry verification record)")
    cache, cache_root = find_verdict_cache(gate_root, state_root, change_name)
    if cache is None:
        return _missing("no verdict cache and no registry verification record")
    sha = cache.get("codebase_commit")
    if sha != branch_tip:
        return _missing(f"verdict cache stale (cache={sha!r}, branch tip={branch_tip!r})",
                        cache_present=True, cache_root=cache_root)
    integrity = validate_cache_for_archive(
        gate_root, change_name, proposal_root=gate_root, cache_root=cache_root)
    if not integrity.get("complete"):
        problems = "; ".join(integrity.get("problems") or [])
        return _missing(f"verdict cache incomplete: {problems}",
                        cache_present=True, cache_root=cache_root)
    if cache_has_failed_ac(cache_root, change_name):
        return {"ready": False, "reason": "cache has failed AC",
                "verification_state": None, "verdict_sha": sha,
                "archive_ready": False, "cache_present": True,
                "cache_failed": True, "cache_root": str(cache_root)}
    return {"ready": True, "reason": "", "verification_state": "passed",
            "verdict_sha": sha, "archive_ready": True,
            "cache_present": True, "cache_failed": False,
            "cache_root": str(cache_root)}
```

- [x] **Step 4: Run test to verify it passes** — 同上命令全绿；`python3 -m pytest tests/unit/test_archive_gate_verifier.py tests/unit/test_verifier_gate_cache_root.py -q` 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 3: exit-code 矩阵 + spec delta（AC-3 / AC-4）

**Files:**
- Create: `openspec/changes/fix-archive-warning-signal-truth/specs/archive-gate-verification/spec.md`（手写 ADDED）
- Create: `tests/integration/test_archive_gate_cache_fallback.bats`

- [x] **Step 1: Write the failing test** — 新 bats 文件（经真实 `verifier_contract_check`；fixture 复用 `test_archive_alignment_gate.bats` 的 `setup` 形态：git init + `openspec/ch-x` 分支 + proposal 2 AC）：

```python
#!/usr/bin/env bats
# verifier contract check ⇒ verdict-cache fallback (fix-archive-warning-signal-truth)

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
  export REPO_ROOT
  TEST_TMP="$(mktemp -d)"
  cd "$TEST_TMP"
  git init -q
  git config user.email "t@t"; git config user.name "T"
  mkdir -p openspec/changes/ch-x .rddf/state/verifier
  printf '## Acceptance\n- [ ] AC-1: a\n- [ ] AC-2: b\n' > openspec/changes/ch-x/proposal.md
  echo "- [x] task" > openspec/changes/ch-x/tasks.md
  git add . && git commit -q -m init
  git branch openspec/ch-x
  SHA=$(git rev-parse openspec/ch-x)
}
teardown() { rm -rf "$TEST_TMP"; }

_seed_cache() {  # $1 = codebase_commit, $2 = verdict json
  printf '{"schema_version":3,"change":"ch-x","codebase_commit":"%s","verdict":%s}\n' \
    "$1" "$2" > .rddf/state/verifier/.ac-verdict-ch-x.json
}
_run_contract() {
  REQ="$1" run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && RDDF_REQUIRE_VERIFIER_CONTRACT='$REQ' verifier_contract_check ch-x '$TEST_TMP'"
}

@test "contract fallback: fresh complete cache ⇒ READY, no warning (default + strict)" {
  _seed_cache "$SHA" '[{"ac_id":"AC-1","status":"pass"},{"ac_id":"AC-2","status":"pass"}]'
  _run_contract no
  [ "$status" -eq 0 ]
  [ "$output" = "" ]
  _run_contract yes
  [ "$status" -eq 0 ]
}

@test "contract fallback: no cache + no registry ⇒ exit 0 + warning in default, blocked in strict" {
  _run_contract no
  [ "$status" -eq 0 ]
  [[ "$output" == *"verification missing"* ]]
  _run_contract yes
  [ "$status" -ne 0 ]
}

@test "contract fallback: stale cache ⇒ blocked in strict, warns in default" {
  _seed_cache "0000000000000000000000000000000000000000" \
    '[{"ac_id":"AC-1","status":"pass"},{"ac_id":"AC-2","status":"pass"}]'
  _run_contract yes
  [ "$status" -ne 0 ]
  _run_contract no
  [ "$status" -eq 0 ]
  [[ "$output" == *"verification missing"* ]]
}

@test "contract fallback: worktree gate root, cache in state root ⇒ READY" {
  WT="$TEST_TMP-wt"
  git worktree add -q -b openspec/wt-branch "$WT"
  mkdir -p "$WT/openspec/changes/ch-x"
  cp openspec/changes/ch-x/proposal.md "$WT/openspec/changes/ch-x/proposal.md"
  _seed_cache "$SHA" '[{"ac_id":"AC-1","status":"pass"},{"ac_id":"AC-2","status":"pass"}]'
  # cache 只在 state root（=.rddf/state of TEST_TMP）
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && RDDF_REQUIRE_VERIFIER_CONTRACT=yes verifier_contract_check ch-x '$WT'"
  [ "$status" -eq 0 ]
  rm -rf "$WT"
}
```

  同时手写 spec delta 文件（ADDED requirement；`## ADDED Requirements` + `### Requirement:` + `#### Scenario:`）：

```markdown
## ADDED Requirements

### Requirement: Verifier contract check SHALL accept a fresh complete verdict cache

When `iteration.json::changes[].verification` has no record for the change, the
verifier contract check SHALL fall back to the verdict cache and SHALL use the
same criterion as the AC archive gate: the cache's `codebase_commit` equals the
`openspec/<change>` branch tip, `validate_cache_for_archive` reports complete,
and the cache has no failed AC (`ac_fingerprint` is NOT compared). A fresh
complete cache SHALL satisfy the contract (READY, no warning); a missing, stale,
incomplete, or failed-AC cache SHALL keep the stable `verification missing:`
machine token and SHALL still block under `RDDF_REQUIRE_VERIFIER_CONTRACT=yes`.

#### Scenario: fresh complete cache satisfies the contract without a registry record

- **GIVEN** `iteration.json` has no `verification` record for the change
- **AND** a verdict cache exists whose `codebase_commit` matches the `openspec/<change>` branch tip with complete verdicts and no failed AC
- **WHEN** `verifier_contract_check` runs
- **THEN** it reports READY with exit 0 and emits no warning
- **AND** the same holds under `RDDF_REQUIRE_VERIFIER_CONTRACT=yes`

#### Scenario: stale or missing cache keeps the machine token and strict blocking

- **GIVEN** `iteration.json` has no `verification` record and no fresh complete verdict cache exists
- **WHEN** `verifier_contract_check` runs
- **THEN** its output keeps the `verification missing:` prefix
- **AND** under `RDDF_REQUIRE_VERIFIER_CONTRACT=yes` it returns non-zero
```

- [x] **Step 2: Run test to verify it fails** — `bats tests/integration/test_archive_gate_cache_fallback.bats` ⇒ 红（当前 fallback 不存在 / strict 会把 fresh cache 当 missing 阻断；bats 本身可能尚未安装也无妨，先跑第 1 条 case 验证）。
- [x] **Step 3: 实现已在 Task 2 完成**（本 Task 不新增产品代码）；确认 `openspec validate --all` 对两个 delta 文件（`specs/align-gate-at-archive/spec.md` + `specs/archive-gate-verification/spec.md`）0 ERROR。
- [x] **Step 4: Run test to verify it passes** — `bats tests/integration/test_archive_gate_cache_fallback.bats` ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 4: `rdd-quick` closeout 回归 + 边界（AC-4 / AC-5）

**Files:**
- Test: `tests/unit/test_archive_gate_verifier.py`（或新 `tests/unit/test_archive_gate_cache_fallback_edges.py`）

- [x] **Step 1: Write the tests**（覆盖 metis 边界清单）：

```python
def test_fallback_handles_corrupt_iteration_json(tmp_path):
    sha = _commit_branch(tmp_path, "ch-x")
    (tmp_path / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".rddf" / "state" / "iteration.json").write_text("{not json")
    _write_proposal(tmp_path, "ch-x", 1)
    _write_cache(tmp_path, "ch-x", sha, [{"ac_id": "AC-1", "status": "pass"}])
    assert check_archive_readiness(tmp_path, "ch-x")["ready"] is True


def test_fallback_change_absent_from_iteration(tmp_path):
    sha = _commit_branch(tmp_path, "ch-x")
    _setup_state_with_verification(tmp_path, {"name": "other", "status": "in_worktree"})
    _write_proposal(tmp_path, "ch-x", 1)
    _write_cache(tmp_path, "ch-x", sha, [{"ac_id": "AC-1", "status": "pass"}])
    assert check_archive_readiness(tmp_path, "ch-x")["ready"] is True


def test_fallback_missing_branch_is_not_ready(tmp_path):
    _init_repo(tmp_path)
    _setup_state_with_verification(tmp_path, {"name": "ch-x", "status": "in_worktree"})
    _write_proposal(tmp_path, "ch-x", 1)
    _write_cache(tmp_path, "ch-x", "abc", [{"ac_id": "AC-1", "status": "pass"}])
    result = check_archive_readiness(tmp_path, "ch-x")
    assert result["ready"] is False
    assert "missing" in result["reason"].lower()


def test_registry_verification_present_still_wins_over_cache(tmp_path):
    """verification 存在（陈旧/失败）时走既有路径，不被 cache 回退覆盖。"""
    sha = _commit_branch(tmp_path, "ch-x")
    _setup_state_with_verification(tmp_path, {
        "name": "ch-x", "status": "in_worktree",
        "verification": {"state": "failed", "verdict_sha": sha, "archive_ready": False}})
    _write_proposal(tmp_path, "ch-x", 1)
    _write_cache(tmp_path, "ch-x", sha, [{"ac_id": "AC-1", "status": "pass"}])
    result = check_archive_readiness(tmp_path, "ch-x")
    assert result["ready"] is False
```

- [x] **Step 2: Run** — `python3 -m pytest tests/unit/test_archive_gate_verifier.py -q` ⇒ 全绿（如红 ⇒ 回 Task 2 修）。
- [x] **Step 3: `rdd-quick` closeout 回归** — `grep -n "verifier_contract_check" -A 6 _lib/quick_closeout.sh` 确认它同样只读 `verifier_contract_check` 的 return code（fallback 只改 READY 判定，不改返回码语义）；跑 `bats tests/integration/test_rdd_quick_closeout.bats`（若存在）或相关 quick bats 全绿。
- [x] **Step 4: Run** — `python3 -m pytest tests/unit/ -q` 绿。
- [x] **Step 5: Defer commit**。

---

### Task 5: 收口门 + 验收报告

**Files:**
- Create: `.rddf/reviews/fix-archive-warning-signal-truth-verify.md`

- [x] **Step 1: 全量门** — `./test.sh --gates` 绿 + `python3 -m pytest tests/unit/ -q` 绿 + `bats tests/integration/test_archive_alignment_gate.bats tests/integration/test_archive_gate_cache_fallback.bats tests/integration/test_archive_gate*.bats` 绿。
- [x] **Step 2: 验收报告** — 写 `.rddf/reviews/fix-archive-warning-signal-truth-verify.md`：AC 逐条证据（命令 + 输出摘要）、spec delta 双文件确认、不写绝对仓库路径。
- [x] **Step 3: Defer commit** — P2 完成后 worktree 内聚合 commit。

---

## 自检（self-review）

- **Spec 覆盖**：AC-1（Task 1）/ AC-2、AC-2b（Task 2）/ AC-3（Task 3）/ AC-4（Task 1+3+4）/ AC-5（Task 2 双路径 + Task 4）/ AC-6（Task 5）。
- **占位符扫描**：无 TBD；每个 Task 含实际测试与实现代码。
- **类型一致**：`_cache_fallback_readiness(gate_root, state_root, change_name) -> dict`（与 `check_archive_readiness` 同返回 dict 形状）；`_MISSING_INPUT_BY_CHECK` 键 = `ChangeAlignmentReport.check_names()` 的 4 项。
- **契约一致**：`verification missing:` 前缀在两条失败分支都保留；`STRICT_CHANGE_GATE=yes` 的 skipped 阻断路径不动。
- **已知取舍**：spec 的 `align-gate-at-archive` 由 P0 生成 delta（只有 1 个 scenario 被替换）；`archive-gate-verification` 的 ADDED requirement 本 plan 手写（`**delta**` 载体只支持单 capability）。
