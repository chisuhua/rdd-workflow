# fix-archive-sibling-commit-semantics Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让派生 change 的机读归属字段 `siblings[].commit` 在 tracked=false 仓里也有**可机判的值** —— 语义为「该 change 的**实现分支 tip**」（与 ADR-0064 已生效的 “implementation commit = openspec 分支 tip” 同一概念），拿不到时**省略该键**。

**Architecture:** 裁决（2026-12-05 用户）定了两件事：① 语义 = 实现分支 tip；② 降级形态 = 省略 `commit` 键。实现分三处：① **取值来源**统一为「该 change 的判决缓存 `codebase_commit`」（它按 ADR-0064 就是分支 tip，且分支删除后仍在 ⇒ 两个写入入口天然**逐值相等**）；② **写入**：iteration 条目新增字段 `implementation_commit_sha`，由两个入口（`post_archive.py` 与 `repair.py::force_mark_archived`）写入，沿用既有的「仅当缺省才写」幂等模式；③ **渲染**：兄弟条目的 `commit` 改读新字段（不再读 `archive_commit_sha`）⇒ 两种仓配置下该字段**含义一致**。

**Tech Stack:** python3（`_lib/iteration/` + `_lib/verifier/cache.py`）、bash（`phase0_approval.sh` 的兄弟块）、bats + pytest、ADR 文档。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/verifier/cache.py` | 新增 `implementation_commit_for(project_root, change_name)` —— 读该 change 的判决缓存 `codebase_commit`（= ADR-0064 的实现提交）；无缓存 ⇒ `None` |
| `_lib/iteration/post_archive.py` | 归档入口：写入 `implementation_commit_sha`（沿用「仅当缺省才写」的幂等模式） |
| `_lib/iteration/repair.py` | 第二入口（`force_mark_archived`）：同语义写入 ⇒ 与归档入口**逐值相等** |
| `skills/rdd-builder/scripts/phase0_approval.sh` | 兄弟块改读 `implementation_commit_sha`（原读 `archive_commit_sha`）⇒ 兄弟条目的 `commit` = 实现提交 |
| `docs/adr/ADR-0065-p0-input-contract.md` | D5 段补**语义定义 + 降级形态表**（grep 可判） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_implementation_commit_lookup.py` | **新增**：取值来源（缓存存在 ⇒ 分支 tip；无缓存 ⇒ `None`；缓存损坏 ⇒ `None` 不抛） |
| `tests/unit/test_iteration_tasks_total.py` | **扩展**：两个写入入口的**逐值相等** + 幂等（重跑不覆盖） |
| `tests/integration/test_archive_sibling_commit_semantics.bats` | **新增**：兄弟条目形态（逐字节确定）+ 降级形态（省略键）+ tracked=true 语义防回归 |

---

### Task 1: 取值来源 helper（判决缓存的 `codebase_commit`）

**Files:**
- Modify: `_lib/verifier/cache.py`
- Create: `tests/unit/test_implementation_commit_lookup.py`

- [x] **Step 1: Write the failing test**

创建 `tests/unit/test_implementation_commit_lookup.py`（**逐字照抄**）：

```python
"""`implementation_commit_for` —— 兄弟条目 `commit` 字段的取值来源。

判据来源：improvement `fix-archive-sibling-commit-semantics` 的 AC-1（语义 =
实现分支 tip，= ADR-0064 的 implementation commit）与 AC-2（两个写入入口逐值相等）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.verifier.cache import (  # noqa: E402
    implementation_commit_for,
    verdict_cache_path,
)


def _write_cache(root: Path, change: str, commit: str) -> None:
    path = verdict_cache_path(root, change)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "schema_version": 2,
        "change": change,
        "codebase_commit": commit,
        "verification_state": "passed",
        "verdict": [],
    }), encoding="utf-8")


def test_the_cached_implementation_commit_is_returned(tmp_path):
    """AC-1：取值 = 判决缓存的 codebase_commit（= ADR-0064 的实现提交）。"""
    _write_cache(tmp_path, "c1", "a" * 40)
    assert implementation_commit_for(tmp_path, "c1") == "a" * 40


def test_no_cache_means_no_commit(tmp_path):
    """降级形态的前提：拿不到 ⇒ None（调用方据此省略 `commit` 键）。"""
    assert implementation_commit_for(tmp_path, "missing") is None


def test_a_corrupt_cache_never_raises(tmp_path):
    """探针永不抛：损坏的缓存 ⇒ None（不是假值）。"""
    path = verdict_cache_path(tmp_path, "broken")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert implementation_commit_for(tmp_path, "broken") is None


def test_a_cache_without_a_commit_is_treated_as_absent(tmp_path):
    path = verdict_cache_path(tmp_path, "empty")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"change": "empty"}), encoding="utf-8")
    assert implementation_commit_for(tmp_path, "empty") is None
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_implementation_commit_lookup.py -q
```
Expected: FAIL —— `ImportError: cannot import name 'implementation_commit_for'`。

- [x] **Step 3: Write minimal implementation**

在 `_lib/verifier/cache.py` 末尾追加（**逐字照抄**）：

```python
def implementation_commit_for(project_root: Path, change_name: str) -> Optional[str]:
    """The **implementation commit** of `change_name` — the openspec branch tip.

    Per ADR-0064 the implementation commit IS the ``openspec/<change>`` branch
    tip, and the verifier's verdict cache stores exactly that value in
    ``codebase_commit`` (its freshness check compares it against
    ``git rev-parse openspec/<change>``). The cache therefore outlives the
    branch (the branch is deleted at archive time) ⇒ it is the one source
    both archive entry points can read to get the *same* value.

    Returns ``None`` when there is no cache, the cache is unreadable/corrupt,
    or it carries no commit — the caller then omits the field rather than
    writing a fake value. Never raises.
    """
    cached = read_verdict_cache(project_root, change_name)
    if not isinstance(cached, dict):
        return None
    commit = cached.get("codebase_commit")
    if not isinstance(commit, str) or not commit.strip():
        return None
    return commit.strip()
```

（`read_verdict_cache` 与 `Optional` 已在该模块内可用；若 `Optional` 未导入则在
`from typing import Optional` 一行补上。）

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_implementation_commit_lookup.py -q
```
Expected: 4 passed。

- [x] **Step 5: Run the neighbouring unit suites**

Run:
```bash
python3 -m pytest tests/unit/test_verifier_discovery_disk.py tests/unit/test_change_status_shared.py -q
```
Expected: 全绿。

---

### Task 2: 两个写入入口写新字段（逐值相等 + 幂等）

**Files:**
- Modify: `_lib/iteration/post_archive.py`
- Modify: `_lib/iteration/repair.py`
- Modify: `tests/unit/test_iteration_tasks_total.py`

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_iteration_tasks_total.py` 的 `TestWriters` 类内追加（**逐字照抄**）：

```python
    def test_both_archive_entry_points_record_the_same_implementation_commit(self, tmp_path):
        """AC-2：两个写入入口产出**逐值相等**的实现提交（不是「存在性」断言）。"""
        from _lib.iteration.post_archive import sync_iteration_after_archive
        from _lib.iteration.repair import force_mark_archived
        from _lib.verifier.cache import verdict_cache_path

        change_dir = tmp_path / "openspec" / "changes" / "c1"
        change_dir.mkdir(parents=True)
        (change_dir / "tasks.md").write_text("- [x] a\n", encoding="utf-8")
        _write_iteration(tmp_path, [{"name": "c1", "status": "in_worktree"}])

        commit = "b" * 40
        cache = verdict_cache_path(tmp_path, "c1")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({
            "schema_version": 2, "change": "c1", "codebase_commit": commit,
            "verification_state": "passed", "verdict": [],
        }), encoding="utf-8")

        sync_iteration_after_archive(str(tmp_path), "c1")
        after_archive = json.loads(
            (tmp_path / ".rddf" / "state" / "iteration.json").read_text()
        )["changes"][0]

        force_mark_archived(str(tmp_path), "c1")
        after_repair = json.loads(
            (tmp_path / ".rddf" / "state" / "iteration.json").read_text()
        )["changes"][0]

        assert after_archive.get("implementation_commit_sha") == commit
        assert after_repair.get("implementation_commit_sha") == commit
        assert after_archive["implementation_commit_sha"] == after_repair["implementation_commit_sha"]

    def test_the_implementation_commit_is_not_overwritten_on_a_rerun(self, tmp_path):
        """AC-3（幂等 pin）：重跑不覆盖既有值（沿用「仅当缺省才写」的既有语义）。"""
        from _lib.iteration.post_archive import sync_iteration_after_archive
        from _lib.verifier.cache import verdict_cache_path

        change_dir = tmp_path / "openspec" / "changes" / "c1"
        change_dir.mkdir(parents=True)
        (change_dir / "tasks.md").write_text("- [x] a\n", encoding="utf-8")
        _write_iteration(tmp_path, [{"name": "c1", "status": "in_worktree"}])

        commit = "c" * 40
        cache = verdict_cache_path(tmp_path, "c1")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({
            "schema_version": 2, "change": "c1", "codebase_commit": commit,
            "verification_state": "passed", "verdict": [],
        }), encoding="utf-8")

        sync_iteration_after_archive(str(tmp_path), "c1")
        entry = json.loads(
            (tmp_path / ".rddf" / "state" / "iteration.json").read_text()
        )["changes"][0]
        assert entry["implementation_commit_sha"] == commit

        # 第二次：缓存里的值变了，但既有条目**不得**被覆盖。
        cache.write_text(json.dumps({
            "schema_version": 2, "change": "c1", "codebase_commit": "d" * 40,
            "verification_state": "passed", "verdict": [],
        }), encoding="utf-8")
        sync_iteration_after_archive(str(tmp_path), "c1")
        entry = json.loads(
            (tmp_path / ".rddf" / "state" / "iteration.json").read_text()
        )["changes"][0]
        assert entry["implementation_commit_sha"] == commit
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_iteration_tasks_total.py -q -k "implementation_commit"
```
Expected: FAIL —— 条目里没有 `implementation_commit_sha`（`KeyError` / `None`）。

- [x] **Step 3: Write minimal implementation**

① `_lib/iteration/post_archive.py`：在 `archive_commit_sha` 那段之后追加（**逐字照抄**）：

```python
    # implementation_commit_sha: the change's **implementation** commit (ADR-0064:
    # the openspec branch tip). Sourced from the verifier's verdict cache, so
    # both archive entry points read the SAME value (AC-2) and it survives the
    # branch deletion. Same idempotency rule: only set when absent.
    if "implementation_commit_sha" not in existing:
        try:
            from _lib.verifier.cache import implementation_commit_for
        except ImportError:  # pragma: no cover - 布局异常时降级为不写
            implementation_commit_for = None
        if implementation_commit_for is not None:
            impl_sha = implementation_commit_for(Path(project_root), change_name)
            if impl_sha:
                fields["implementation_commit_sha"] = impl_sha
```

② `_lib/iteration/repair.py`：在 `archive_commit_sha` 那段之后追加（**逐字照抄**）：

```python
    if "implementation_commit_sha" not in existing:
        try:
            from _lib.verifier.cache import implementation_commit_for
        except ImportError:  # pragma: no cover - 布局异常时降级为不写
            implementation_commit_for = None
        if implementation_commit_for is not None:
            impl_sha = implementation_commit_for(Path(project_root), change_name)
            if impl_sha:
                fields["implementation_commit_sha"] = impl_sha
```

（`Path` 若未导入，在文件顶部补 `from pathlib import Path`。）

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_iteration_tasks_total.py -q
```
Expected: 全绿（既有 P1/P2 用例不受影响 —— 新字段只在有判决缓存时写）。

- [x] **Step 5: Run the neighbouring suites**

Run:
```bash
python3 -m pytest tests/unit/test_verifier_discovery_disk.py tests/unit/test_implementation_commit_lookup.py -q
```
Expected: 全绿。

---

### Task 3: 兄弟渲染读新字段 + 条目形态逐字节确定

**Files:**
- Modify: `skills/rdd-builder/scripts/phase0_approval.sh`（SIBLING_CHANGES 块）
- Create: `tests/integration/test_archive_sibling_commit_semantics.bats`

- [x] **Step 1: Write the failing test**

创建 `tests/integration/test_archive_sibling_commit_semantics.bats`（**逐字照抄**）：

```bash
#!/usr/bin/env bats
# tests/integration/test_archive_sibling_commit_semantics.bats
#
# fix-archive-sibling-commit-semantics：派生 change 的机读归属字段
# `siblings[].commit` 的语义与降级形态。
#
#   语义（2026-12-05 用户裁决）：= 该 change 的**实现分支 tip**
#         （与 ADR-0064 的 "implementation commit = openspec branch tip" 同一概念）
#   降级形态：拿不到 sha ⇒ **省略 `commit` 键**（不是 `commit: unknown`）

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    mkdir -p "$TEST_TMP/.rddf/state/builder" "$TEST_TMP/.rddf/state/verifier"
    printf '{"version": 6, "updated_at": "2026-12-05T00:00:00+00:00", "current_phase": "phase-1", "changes": []}\n' \
        > "$TEST_TMP/.rddf/state/iteration.json"
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

# 复刻 phase0_approval.sh 的 SIBLING_CHANGES 块（兄弟识别 + 条目取值）。
_siblings() {
    SI="$1" CUR="$2" ROOT="$TEST_TMP" python3 -c '
import glob, json, os
si, cur, root = os.environ["SI"], os.environ["CUR"], os.environ["ROOT"]
names = []
for f in sorted(glob.glob(os.path.join(root, ".rddf", "state", "builder", "*.json"))):
    try:
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception:
        continue
    name = d.get("change_name") or os.path.basename(f)[:-5]
    if not name or name == cur:
        continue
    if (d.get("improvement_name") or "") != si and name != si:
        continue
    names.append(name)
try:
    with open(os.path.join(root, ".rddf", "state", "iteration.json"), encoding="utf-8") as fh:
        it = json.load(fh)
except Exception:
    it = {}
idx = {c.get("name"): c for c in (it.get("changes") or []) if isinstance(c, dict)}
out = []
for n in sorted(names):
    c = idx.get(n) or {}
    if c.get("status") in ("archived", "archived_partial"):
        out.append(n + ":" + (c.get("archived_at") or "")[:10] + ":" + (c.get("implementation_commit_sha") or ""))
    else:
        out.append(n)
print(",".join(out))
'
}

_write_handoff() {
    local name="$1" improvement="$2"
    printf '{"change_name": "%s", "improvement_name": "%s"}\n' "$name" "$improvement" \
        > "$TEST_TMP/.rddf/state/builder/$name.json"
}

_write_iteration_entry() {
    printf '{"version": 6, "updated_at": "2026-12-05T00:00:00+00:00", "current_phase": "phase-1", "changes": [{"name": "%s", "status": "%s", "archived_at": "%s", "implementation_commit_sha": "%s"}]}\n' \
        "$1" "$2" "$3" "$4" > "$TEST_TMP/.rddf/state/iteration.json"
}

@test "AC-1/AC-2: an archived sibling carries its implementation commit" {
    _write_handoff sibling-a shared-improvement
    _write_iteration_entry sibling-a archived 2026-12-03T00:00:00+00:00 "1111111111111111111111111111111111111111"
    run _siblings shared-improvement current-change
    [ "$status" -eq 0 ]
    [[ "$output" == *"sibling-a:2026-12-03:1111111111111111111111111111111111111111"* ]]
}

@test "AC-4 (降级形态): an archived sibling without the sha omits the commit key" {
    _write_handoff sibling-b shared-improvement
    _write_iteration_entry sibling-b archived 2026-12-03T00:00:00+00:00 ""
    run _siblings shared-improvement current-change
    [ "$status" -eq 0 ]
    # 形态 = `name:archived_at:`（第三段为空）⇒ 渲染端据此省略 `commit` 键
    [[ "$output" == *"sibling-b:2026-12-03:"* ]]
    [[ "$output" != *"unknown"* ]]
}

@test "AC-4: a not-yet-archived sibling carries only its name" {
    _write_handoff sibling-c shared-improvement
    _write_iteration_entry sibling-c in_worktree "" ""
    run _siblings shared-improvement current-change
    [ "$status" -eq 0 ]
    [[ "$output" == *"sibling-c"* ]]
    [[ "$output" != *"sibling-c:"* ]]
}

@test "wiring: the sibling block reads implementation_commit_sha (not archive_commit_sha)" {
    run grep -c "implementation_commit_sha" "$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
    run grep -c "c.get(\"archive_commit_sha\")" "$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh"
    [ "$status" -ne 0 ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
bats tests/integration/test_archive_sibling_commit_semantics.bats
```
Expected: AC-1 与 wiring 两条失败（兄弟块仍读 `archive_commit_sha`）；AC-4 两条通过（现有形态已是「第三段为空 ⇒ 省略键」）。

- [x] **Step 3: Write minimal implementation**

修改 `skills/rdd-builder/scripts/phase0_approval.sh` 的 SIBLING_CHANGES 块：把

```python
        out.append(n + ":" + (c.get("archived_at") or "")[:10] + ":" + (c.get("archive_commit_sha") or ""))
```

改为

```python
        # commit = 该 change 的**实现提交**（ADR-0064：openspec 分支 tip）——
        # 不是 archive_commit_sha（那个字段在 tracked=false 下恒为空、在 tracked=true
        # 下指归档提交 ⇒ 两种仓配置含义不同 ⇒ 归属字段用统一语义）。
        out.append(n + ":" + (c.get("archived_at") or "")[:10] + ":" + (c.get("implementation_commit_sha") or ""))
```

（渲染端 `generate_full_proposal.py` 已有「第三段为空 ⇒ 省略 `commit` 键」的逻辑 ⇒ **无需改动**。）

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
bats tests/integration/test_archive_sibling_commit_semantics.bats
```
Expected: 4/4 全绿。

- [x] **Step 5: Run the neighbouring suites**

Run:
```bash
bats tests/integration/test_rdd_builder_phase0_source_resolution.bats tests/integration/test_archive_worktree_artifact_sync.bats
```
Expected: 15/15 与 17/17 全绿。

---

### Task 4: 契约成文（ADR-0065 D5）+ tracked=true 语义防回归

**Files:**
- Modify: `docs/adr/ADR-0065-p0-input-contract.md`（D5 段）
- Modify: `tests/integration/test_archive_sibling_commit_semantics.bats`（追加 AC-5 断言）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_archive_sibling_commit_semantics.bats` 末尾追加（**逐字照抄**）：

```bash
@test "AC-1/AC-4: the contract text states the semantics and the degradation shape (grep-able)" {
    run grep -c "implementation_commit_sha" "$REPO_ROOT/docs/adr/ADR-0065-p0-input-contract.md"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
    run grep -c "实现分支 tip" "$REPO_ROOT/docs/adr/ADR-0065-p0-input-contract.md"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
    run grep -c "省略" "$REPO_ROOT/docs/adr/ADR-0065-p0-input-contract.md"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
}

@test "AC-5 (防回归): archive_commit_sha keeps its tracked=true meaning (the archive commit)" {
    # tracked=true 分支的既有语义**不动**：archive_commit_sha = 归档自动提交后的 HEAD。
    # 本稿只新增 implementation_commit_sha 字段，兄弟条目改读新字段。
    run grep -c 'archive_commit_sha=\$(git -C "\$main_root" rev-parse HEAD' \
        "$REPO_ROOT/_lib/archive.sh"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
bats tests/integration/test_archive_sibling_commit_semantics.bats
```
Expected: 契约那条失败（ADR-0065 里还没有这些字样）；AC-5 那条**应已通过**（既有实现未动）。

- [x] **Step 3: Write minimal implementation**

在 `docs/adr/ADR-0065-p0-input-contract.md` 的 D5 段末尾追加（**逐字照抄**）：

```markdown
#### D5 补充 —— 兄弟条目 `commit` 字段的语义（2026-12-05 裁决，已实施）

`siblings[].commit` = 该 change 的**实现分支 tip**（= `openspec/<change>` 分支的 tip），
与 ADR-0064 的「implementation commit = openspec 分支 tip」**同一概念** —— verifier 的判决锚点
与归属链用同一个可机判值。

取值来源 = 该 change 的判决缓存 `codebase_commit`（`.rddf/state/verifier/.ac-verdict-<change>.json`），
写入 iteration 条目的 **`implementation_commit_sha`** 字段（两个归档入口同源 ⇒ 逐值相等；
沿用「仅当缺省才写」的幂等模式 ⇒ 重跑不覆盖）。

**为什么不用 `archive_commit_sha`**：该字段在 `tracked=false` 下恒为空（归档的目录移动永不进
commit），在 `tracked=true` 下指「归档自动提交后的 HEAD」⇒ 同一字段在两种仓配置下含义不同。
兄弟条目改用 `implementation_commit_sha` 后，**两种仓配置含义一致**；`archive_commit_sha`
的既有语义**不动**（tracked=true 的防回归断言见 AC-5）。

降级形态（**省略键**，不是 `commit: unknown`）：

| 情形 | 条目形态 | 语义 |
|---|---|---|
| 兄弟已归档且有实现提交 | `{change, archived_at, commit}` | `commit` = 实现分支 tip |
| 兄弟已归档但拿不到实现提交（历史条目：分支已删、sha 不可 reconstruct） | `{change, archived_at}` | **省略 `commit` 键** |
| 兄弟未归档 | `{change}` | **省略 `archived_at` 与 `commit`** |

两种省略的**条目形态本身无法区分**（「已归档缺 sha」与「未归档」）⇒ 语义区别只存在于本段文档。
```

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
bats tests/integration/test_archive_sibling_commit_semantics.bats
```
Expected: 6/6 全绿。

- [x] **Step 5: Run the ADR shape gate and the markdown gate**

Run:
```bash
bash skills/rdd-arch/scripts/adr_shape_check.sh --all --diff-baseline
python3 tests/scripts/check_md_links.py --all
```
Expected: 形态门「新增 0」；markdown 门 rc=0。

---

### Task 5: 门与回归

**Files:**
- Modify: `.rddf/plans/fix-archive-sibling-commit-semantics.md`（本文件：偏离声明与门证据）

- [x] **Step 1: Run the local gates**

Run:
```bash
./test.sh --gates
```
Expected: `✅ ALL PASSED`。

- [x] **Step 2: Run the regression comparison**

Run:
```bash
bash tests/scripts/report_regression.sh
```
Expected: `新增失败: 0`。

- [x] **Step 3: Run the python suites**

Run:
```bash
python3 -m pytest tests/unit -q
python3 -m pytest tests/integration -q
```
Expected: 全绿。

- [x] **Step 4: Verify the semantic end-to-end on a real archived change**

Run:
```bash
python3 -c "
import json
from pathlib import Path
p = Path('.rddf/state/verifier/.ac-verdict-fix-p0-delta-carrier-form-classifier.json')
d = json.loads(p.read_text())
print('实现提交 =', d['codebase_commit'])
print('分支 tip =', '93addafa80e101b01da751eeac2dbf826676ff98')
assert d['codebase_commit'] == '93addafa80e101b01da751eeac2dbf826676ff98'
print('✅ 判决缓存的 codebase_commit == 归档前的实现分支 tip ⇒ 新字段的取值来源与 ADR-0064 一致')
"
```
Expected: 断言通过。

- [x] **Step 5: Record the gate evidence in the plan**

在「偏离声明」段追加：`门：./test.sh --gates ✅ ALL PASSED；report_regression 新增失败 0；pytest unit/integration 全绿。`

---

## 偏离声明（实施期填写）

### D-1 **plan 的 bats 测的是「复刻的实现」⇒ 弱断言**（已改为跑真代码）

plan 的 Task 4 Step 1 让 bats **复制**一段兄弟识别逻辑再测它 ⇒ 断言打的是**副本**
（副本与实现漂移时测试仍绿 ⇒ 零判别力）。⇒ 已改为**从 `phase0_approval.sh` 里抽取真实的
那段 python 块**（正则定位 `SIBLING_CHANGES=$(… python3 -c '<block>')`）并执行 ⇒ 断言打的是真代码。

### D-2 **既有套件因语义变更而红**（预期后果，测试须改到新字段 + 补防混用用例）

`test_rdd_builder_phase0_source_resolution.bats` 的「ADR-0065 D5: 已归档兄弟带 archived_at 与
commit」用例的 fixture 用 `archive_commit_sha` ⇒ 语义改到 `implementation_commit_sha` 后它
如实变红。⇒ 已把 fixture 改到新字段（**断言的结构与强度不变**：仍断言
`archived_at: 2026-12-02, commit: 60752bd6}`），并**新增一条**用例：iteration 条目里两个
字段都存在时，归属字段必须取 `implementation_commit_sha`、且**不得**出现 `archive_commit_sha`
⇒ 防「两处取值混用」（该用例是本轮实测里最容易漏的一条）。

### D-3 **新写的用例踩了 bats 的退出码陷阱**（实现是对的、测试判错了）

断言「输出里**不应**出现某个值」时写成 `grep -q 'X' file && { echo …; false; }` ⇒
**「没找到」时 grep 返回 1 ⇒ `&&` 短路 ⇒ 整条表达式的退出码是 1 ⇒ bats 以最后一条命令的
退出码为准 ⇒ 整条测试被判红**（而实现其实正确）。⇒ 已改为 bats 惯用写法：
`run grep -q 'X' file` + `[ "$status" -ne 0 ]`，并在用例注释里写明这个坑。

### D-4 plan 的一步路径假设有误（state 目录不共享给 worktree）

plan 的 Task 5 Step 4 要读判决缓存来核对「判决缓存的 `codebase_commit` == 归档前的实现分支 tip」，
但 `.rddf/state/` **不共享给 worktree**（判决缓存在主仓）⇒ 该步在**主仓**执行（结果一致：
`93addafa80e1…`）。**不改实现**（取值来源本就与目录无关）。

### D-5 **实施期把「两处逐字重复的写入块」改成共享 helper**（结构保证取代测试保证）

plan 原设计是在 `post_archive.py` 与 `repair.py` 各写一份取值块 —— 但 AC-2 要的是
「两个入口产出**同一语义**」，两份副本一致是靠测试兜着的，不是靠结构。
⇒ 改为 `post_archive.apply_implementation_commit(existing, fields, project_root, change_name)`
**单点实现**，两个入口都调它 ⇒ 逐值相等由构造保证。
`repair.py` 侧用**函数级** import（该模块与 `post_archive` 互为函数级依赖，
模块级交叉 import 有环风险 —— 仓内已有同类 circular-import 的先例注释）。

helper 同时补齐三条防御（原 plan 只写了前两条）：`existing` 已有该键 ⇒ 不写（幂等）；
`_lib.verifier.cache` 不可导入 ⇒ 静默不写；取值探针抛异常 ⇒ 捕获后不写（记账不得影响归档）。

### D-6 **iteration schema 补声明新字段**（plan 未列）

`additionalProperties: true` ⇒ 不声明也能写入、门也不报错；但 `archive_commit_sha` 是**声明过的**
字段，schema 即该文件的字段清单 ⇒ 新字段不声明会让清单不完整。
⇒ 已在 `_lib/schemas/iteration_schema.json` 声明 `implementation_commit_sha`，并在
`archive_commit_sha` 的 description 里加一句**反向提示**（归属字段用的是新字段，不是它）——
因为「两个 sha 字段」正是将来最容易被混用的一对。

### D-7 **lint 观察（范围外，未动）**

`python3 -m ruff check` 对这三个文件报 **3 处 unused import**（`post_archive.py:31/33`、
`repair.py:15`）。已核实**主仓基线同样报这 3 处** ⇒ 先存问题，非本次引入；且仓库的 ruff 门
只覆盖 `skills/_lib/`，`_lib/` 不在门内。⇒ **本次不顺手清理**（范围外历史遗留只记录）。

### D-8 **发现：裁决换成 ④ 后，改进项 Out Scope 的一条前提不再成立**（记为待裁决，本稿不动）

改进项把「已归档 change 的历史条目」列入 Out Scope，理由是 metis 的论证：
「HEAD 已移动 ⇒ sha 不可 reconstruct ⇒ 写进去是**假值**」（B-7）。

该论证成立的前提是**候选 ①（归档时主干 HEAD）**。用户裁决改为**候选 ④（实现分支 tip）**后：
分支 tip 是一个**固定的 commit**，不随后续提交漂移，且**已被判决缓存权威记录**
（`.rddf/state/verifier/.ac-verdict-<change>.json::codebase_commit`）——
本仓实测有 **62 份**这样的缓存存在 ⇒ 对这些 change 而言，实现提交是**可得的真值**，
不是假值。

⇒ 且**零新代码即可回填**：`rddf archive-sync --all` 走的正是
`sync_iteration_after_archive(...)`（已核实 `_lib/cli/archive_sync_cmd.py:96`），
D-5 引入的共享 helper 在该路径上会「仅当缺省才写」⇒ 一次调用即可补齐历史条目的
`implementation_commit_sha`。

**本稿刻意不执行该回填**，两条理由：
1. `iteration.json` 是**状态文件**，仓内既有 bats 依赖其当前形态
   （AGENTS.md 记有「其他 bats 测试依赖 stale state，删除会级联失败」的先例）
   ⇒ 在同一 change 里既改代码又批量改状态，会让「测试红是代码引起还是状态引起」不可区分；
2. 回填属于**存量数据治理**，与 AC-1…AC-6 的交付面正交。

⇒ 交主会话/用户择机单独执行（建议顺序：本 change 合并归档完 → 单独跑
`rddf archive-sync --all` → 跑一次 `./test.sh --gates` 与回归门确认无级联失败）。
若决定不做，`{change, archived_at}` 的降级形态对历史条目继续生效（语义已成文，不算缺陷）。

### 门与回归证据

`./test.sh --gates` ✅ ALL PASSED（openspec validate 173 passed / 0 failed；ADR 形态门
「存量 163 项已冻结、新增 0」；markdown drift 391 files scanned、rc=0；mypy --strict 干净）；
`bash tests/scripts/report_regression.sh` **新增失败 0**（重构后重跑一次，结论与重构前一致）；
`python3 -m pytest tests/unit -q` 3962 passed / 3 skipped；`tests/integration -q` 201 passed。
定向：`test_archive_sibling_commit_semantics.bats` 7/7、
`test_rdd_builder_phase0_source_resolution.bats` 16/16（15 既有 + 1 新增）、
`test_implementation_commit_lookup.py` 4/4、`test_iteration_tasks_total.py` 29/29。

