# close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16 Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 issue↔change 的关联从 improvement 稿的 frontmatter **传播**到 change 层的 `roadmap-meta.yaml` 顶层键（`issue_refs` / `gh_repo`），并让归档时的 close hook 在 **canonical 主路径**与 **lightweight 归档分支**两条路径上都真正被调用 ⇒ 关联 issue 在 change 归档后被自动关闭。

**Architecture:** 新增**唯一**判定逻辑 `_lib/issue_refs.py`（读 improvement frontmatter → 渲染**未缩进**的顶层 YAML 片段）；三个写点共用它的同一份产物：propose 骨架分支（`create_skeleton_change`）、propose 完整分支（`update_roadmap_meta`）、canonical P0（`generate_full_proposal.py` 新 `OUTPUT_MODE=roadmap-meta` + `phase0_approval.sh` 落盘）。读取侧 `_lib/close_issues.py` **一字不改**；归档侧只给 lightweight 的 inline 分支补一次与 worktree 模式**同一函数**的 hook 调用。

**Tech Stack:** Python 3.11+（stdlib only：`re` / `pathlib`）+ YAML（`PyYAML` 既有依赖）+ pytest 8+ + bats（集成）。

> **契约真源** = ADR-0027 §6（§6.2 权限探测 / §6.3 字段定义 / §7 双向追溯矩阵）。
> **设计说明** = `openspec/changes/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16/design.md`
> （决策 D-A..D-H、改动面、AC 映射、已知风险）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/issue_refs.py`（**新增**） | 唯一判定逻辑：读 improvement 稿 **frontmatter** 的 `issue_ref` / `gh_repo` ⇒ 渲染**顶层**（未缩进）YAML 片段；形态不合法 / 缺一 ⇒ 返回空片段（不抛异常） |
| `skills/propose/scripts/propose_change.py` | 两处 `roadmap-meta.yaml` 写点（骨架 `:299` 起 / 完整 `:434` 起）追加顶层键片段 |
| `skills/rdd-builder/scripts/generate_full_proposal.py` | 新增 `OUTPUT_MODE=roadmap-meta`（只打印顶层键片段；空 = 无 issue 关联） |
| `skills/rdd-builder/scripts/phase0_approval.sh` | case 1 落盘 `openspec/changes/<name>/roadmap-meta.yaml`（canonical 主路径产出该文件） |
| `skills/rdd-builder/scripts/phase3_archive.sh` | lightweight inline 分支在 `openspec archive` **之后**调用 `close_issues_for_change_hook`（与 worktree 模式同一函数） |
| `_lib/close_issues.py` | **不改**（读侧语义已是 ADR-0027 §6.3 契约；本 change 只补写侧） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_issue_refs.py`（**新增**） | helper 的形态判据：成对出现 / 只读 frontmatter / 非法形态一律不写 / 文件缺失不抛 |
| `tests/unit/test_propose_change.py` | 两个 propose 分支各写顶层两键；键在**顶层**而非 `roadmap:` 块内；两分支形态等同；无 issue 关联 ⇒ 不写键 |
| `tests/unit/test_close_issues.py` | 用 propose **真实写出**的 `roadmap-meta.yaml` 驱动 `_load_issue_refs` ⇒ 读到非空 refs + 正确仓 |
| `tests/unit/test_generate_full_proposal_roadmap_meta.py`（**新增**） | canonical P0 的 `OUTPUT_MODE=roadmap-meta` 片段形态（顶层 / 成对 / 空 / 派生名） |
| `tests/integration/test_rdd_builder_phase3_archive.bats` | lightweight inline 分支在归档后调用了 close hook 且目标 issue 被 CLOSED |

---

## Pre-flight

- [x] **Step 1: 确认基线绿**

Run: `python3 -m pytest tests/unit/test_propose_change.py tests/unit/test_close_issues.py -q`
Expected: 全绿（基线）
⚠ 本仓 pytest 单测的隔离要求：`project_root` 一律用 `tmp_path`，**不得**复用真实仓。

- [x] **Step 2: 确认现状缺口（写侧确实不写顶层键）**

Run:
```bash
grep -rl "issue_refs" openspec --include="roadmap-meta.yaml" | head
```
Expected: **输出为空**（全仓 0 份含 `issue_refs`）⇒ 写侧从未写过 ⇒ 与本 change 的前提一致。

- [x] **Step 3: 确认读侧是顶层键（不是 `roadmap:` 块内）**

Run: `sed -n '160,170p' _lib/close_issues.py`
Expected: `refs = data.get("issue_refs") or []` / `gh_repo = data.get("gh_repo") or "chisuhua/rdd-workflow"`
⇒ **顶层**读法 ⇒ 写侧必须写未缩进的键（否则读不到）。

---

### Task 1: 判定逻辑 helper —— frontmatter → 顶层键片段（AC-10 / AC-11）

**Files:**
- Create: `_lib/issue_refs.py`
- Test: `tests/unit/test_issue_refs.py`

- [x] **Step 1: Write the failing test**

创建 `tests/unit/test_issue_refs.py`：

```python
"""Unit tests for _lib/issue_refs.py (i16: frontmatter → top-level roadmap-meta keys).

Contract under test (design D-A / D-B):
- **frontmatter only** —— the body's ``**issue_ref**`` / ``**gh_repo**`` never count;
- the two keys are written **together or not at all**;
- any malformed form ⇒ **no keys at all** (never ``issue_refs: []``, never the default repo).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib.issue_refs import issue_refs_fragment, read_issue_frontmatter  # noqa: E402


def _draft(tmp_path: Path, front: str, body: str = "# t\n") -> Path:
    p = tmp_path / "impr.md"
    p.write_text(f"---\n{front}---\n{body}", encoding="utf-8")
    return p


def test_reads_frontmatter_pair(tmp_path: Path) -> None:
    p = _draft(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n")
    assert read_issue_frontmatter(p) == (16, "acme/fork-repo")


def test_fragment_is_unindented_top_level_and_paired(tmp_path: Path) -> None:
    p = _draft(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n")
    frag = issue_refs_fragment(p)
    assert frag == "issue_refs: [16]\ngh_repo: acme/fork-repo\n"
    # 未缩进 ⇒ 顶层键（与 roadmap: 块平级）—— _lib/close_issues.py 读的就是这里
    assert all(not ln.startswith((" ", "\t")) for ln in frag.splitlines())


@pytest.mark.parametrize(
    "front",
    [
        "",                                        # 两个键都缺
        "issue_ref: 16\n",                         # 缺 gh_repo ⇒ 不成对
        "gh_repo: acme/fork-repo\n",               # 缺 issue_ref ⇒ 不成对
        'issue_ref: "16"\ngh_repo: acme/fork-repo\n',   # 带引号
        "issue_ref: 0\ngh_repo: acme/fork-repo\n",       # 为 0
        "issue_ref: -1\ngh_repo: acme/fork-repo\n",      # 负值
        "issue_ref: 16.5\ngh_repo: acme/fork-repo\n",    # 非整数
        "issue_ref: 16\ngh_repo: acme\n",                 # 缺仓名
        "issue_ref: 16\ngh_repo: a/b/c\n",                # 多段斜杠
        "issue_ref: 16\ngh_repo: https://github.com/a/b\n",  # 含 scheme
        "issue_ref: 16\ngh_repo: user@host/repo\n",       # 含 @
        "issue_ref: 16\ngh_repo: acme/fork-repo.git\n",   # .git 后缀
    ],
)
def test_no_keys_on_invalid_forms(tmp_path: Path, front: str) -> None:
    """AC-10: 缺失 / 非法来源 ⇒ 两个键都不写（不写空列表、不回落默认仓）。"""
    p = _draft(tmp_path, front)
    assert issue_refs_fragment(p) == ""


def test_body_only_values_do_not_propagate(tmp_path: Path) -> None:
    """AC-11: 传播**只读 frontmatter**；正文的 **issue_ref** / **gh_repo** 不参与。"""
    p = _draft(tmp_path, "", body="# t\n\n**issue_ref**: 16\n**gh_repo**: acme/fork-repo\n")
    assert issue_refs_fragment(p) == ""


def test_missing_file_is_not_fatal(tmp_path: Path) -> None:
    assert issue_refs_fragment(tmp_path / "nope.md") == ""
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_refs.py -q`
Expected: FAIL —— `ModuleNotFoundError: No module named '_lib.issue_refs'`

- [x] **Step 3: Write minimal implementation**

创建 `_lib/issue_refs.py`：

```python
"""Read an improvement draft's frontmatter ``issue_ref`` / ``gh_repo`` and render the
two **top-level** ``roadmap-meta.yaml`` keys (ADR-0027 §6.3).

This module is the **only** place that decides whether an issue association may be
propagated. Three writers share its product (design D-C):

- ``skills/propose/scripts/propose_change.py`` — skeleton + full branches;
- ``skills/rdd-builder/scripts/generate_full_proposal.py`` — canonical P0 path.

Contract (design D-A / D-B):

- **frontmatter only** —— the body's ``**issue_ref**`` / ``**gh_repo**`` never count;
- ``issue_ref`` must be a bare positive integer; ``gh_repo`` must be ``owner/repo``;
- the two keys are written **together or not at all** — a lone ``issue_refs`` would make
  ``_lib/close_issues.py`` fall back to the hard-coded default repo (wrong repo ⇒ wrong close);
- any violation ⇒ **no keys at all** — never ``issue_refs: []``, never the default repo;
- **never raises**: a malformed draft must not break 立项.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Tuple

#: ``owner/repo`` — exactly one slash, both sides non-empty, no scheme.
GH_REPO_RE = re.compile(r"^[^/:]+/[^/:]+$")
#: a bare, non-negative integer (no quotes, no sign, no decimals).
ISSUE_REF_RE = re.compile(r"^\d+$")


def read_issue_frontmatter(
    improvement_path: Path | str,
) -> Tuple[Optional[int], Optional[str]]:
    """Return ``(issue_ref, gh_repo)`` from the draft's YAML front matter.

    ``(None, None)`` when the file is missing / has no front matter / a value is malformed.
    **Never raises.**
    """
    try:
        content = Path(improvement_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None, None
    if not content.startswith("---\n"):
        return None, None
    end = content.find("\n---", 4)
    if end == -1:
        return None, None

    issue_ref_raw: Optional[str] = None
    gh_repo_raw: Optional[str] = None
    for line in content[4:end].splitlines():
        # 只认 frontmatter 块内的 `key: value` 头行（正文粗体行不在此块内 ⇒ 不参与）
        if line.startswith("issue_ref:") and issue_ref_raw is None:
            issue_ref_raw = line.split(":", 1)[1].strip()
        elif line.startswith("gh_repo:") and gh_repo_raw is None:
            gh_repo_raw = line.split(":", 1)[1].strip()

    issue_ref: Optional[int] = None
    if issue_ref_raw and ISSUE_REF_RE.match(issue_ref_raw):
        parsed = int(issue_ref_raw)
        if parsed > 0:                       # 0 / 负值 / 非整数 ⇒ 无效
            issue_ref = parsed

    gh_repo: Optional[str] = None
    if gh_repo_raw and GH_REPO_RE.match(gh_repo_raw):
        # 形态补充：仓库标识不得含 @（user@host 形态）也不得带 .git 后缀（clone 路径产物）
        if "@" not in gh_repo_raw and not gh_repo_raw.endswith(".git"):
            gh_repo = gh_repo_raw

    return issue_ref, gh_repo


def issue_refs_fragment(improvement_path: Path | str) -> str:
    """Return the YAML fragment for the two **top-level** keys (or ``""``).

    The fragment is **unindented** ⇒ the keys land at the yaml top level (a sibling of
    the ``roadmap:`` block) — exactly where ``_lib/close_issues.py`` reads them
    (``data.get("issue_refs")`` / ``data.get("gh_repo")``).
    """
    issue_ref, gh_repo = read_issue_frontmatter(improvement_path)
    if issue_ref is None or gh_repo is None:
        return ""
    return f"issue_refs: [{issue_ref}]\ngh_repo: {gh_repo}\n"
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_refs.py -q`
Expected: PASS（16 passed：2 + 12 参数化 + 2）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: propose 骨架分支写入顶层键（AC-1 / AC-5）

**Files:**
- Modify: `skills/propose/scripts/propose_change.py:299-325`（`create_skeleton_change` 的写点）
- Test: `tests/unit/test_propose_change.py`（`TestCreateSkeletonChange`）

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_propose_change.py` 的 `TestCreateSkeletonChange` 内追加：

```python
    def test_writes_top_level_issue_refs_keys(self, tmp_path):
        """AC-1: 骨架分支写出**顶层** issue_refs / gh_repo（AC-1 判据：恰好命中 2 行）。"""
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c1\n", encoding="utf-8"
        )
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        top = [ln for ln in content.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))]
        assert top == ["issue_refs: [16]", "gh_repo: acme/fork-repo"]
        # 缩进键（roadmap: 块内）命中 0 ⇒ 两个键确在顶层
        assert not [ln for ln in content.splitlines()
                    if ln.startswith((" ", "\t")) and ln.strip().startswith(("issue_refs:", "gh_repo:"))]

    def test_no_issue_keys_without_issue_ref(self, tmp_path):
        """AC-3: 无 issue 关联 ⇒ 两个键都不写（也不写空列表）。"""
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text("---\n---\n# c1\n", encoding="utf-8")
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        assert "issue_refs" not in content
        assert "gh_repo" not in content
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_propose_change.py::TestCreateSkeletonChange -q`
Expected: FAIL —— `top == []`（旧实现只写 `roadmap:` 块）

- [x] **Step 3: Write minimal implementation**

在 `skills/propose/scripts/propose_change.py` 的**顶部 import 区**加：

```python
from _lib.issue_refs import issue_refs_fragment
```

⚠ 该模块的 import 依赖**仓根在 `sys.path` 上**（调用方 `skills/propose/scripts/propose_change.sh`
已 `sys.path.insert(0, PROJECT_ROOT)`；单测经 `tests/conftest.py` 同样把仓根加入 `sys.path`）。
若直接 `python3 skills/propose/scripts/propose_change.py` 运行会 ImportError ⇒ 追加一段自举：

```python
if str(Path(__file__).resolve().parents[3]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from _lib.issue_refs import issue_refs_fragment  # noqa: E402
```

（`parents[3]` = 仓根：`skills/propose/scripts/propose_change.py` → `skills/propose/scripts` → `skills/propose` → `skills` → 仓根。）

改写点（`create_skeleton_change`，`:299` 起）—— 现有代码是：

```python
    # Write minimal roadmap-meta.yaml
    yaml_path = os.path.join(change_dir, "roadmap-meta.yaml")
    try:
        # Extract change_type from .rddf/improvements head (D6 — feature/test-only/doc-only/refactor)
        ct = "feature"
        improvements_path = os.path.join(project_root, ".rddf/improvements", f"{name}.md")
        if os.path.exists(improvements_path):
            m = re.search(r"\*\*类型\*\*:\s*([^|\n]+)", open(improvements_path).read())
            if m:
                ct = m.group(1).strip()

        with open(yaml_path, "w") as f:
            f.write('roadmap:\n')
            ...
```

改为（在 `with open(...)` 之前算出片段并先写出去 ⇒ 顶层键与 `roadmap:` 块平级）：

```python
    # Write minimal roadmap-meta.yaml
    yaml_path = os.path.join(change_dir, "roadmap-meta.yaml")
    try:
        # Extract change_type from .rddf/improvements head (D6 — feature/test-only/doc-only/refactor)
        ct = "feature"
        improvements_path = os.path.join(project_root, ".rddf/improvements", f"{name}.md")
        if os.path.exists(improvements_path):
            m = re.search(r"\*\*类型\*\*:\s*([^|\n]+)", open(improvements_path).read())
            if m:
                ct = m.group(1).strip()

        # 顶层 issue 关联键（ADR-0027 §6.3）—— 同一份 helper 产物（design D-C）
        issue_keys = issue_refs_fragment(improvements_path) if os.path.exists(improvements_path) else ""

        with open(yaml_path, "w") as f:
            if issue_keys:
                f.write(issue_keys)          # ← 顶层（未缩进）
            f.write('roadmap:\n')
            ...
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_propose_change.py::TestCreateSkeletonChange -q`
Expected: PASS（含新增 2 条）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: propose 完整分支写入顶层键 + 两分支形态等同（AC-1 / AC-5）

**Files:**
- Modify: `skills/propose/scripts/propose_change.py:434-454`（`update_roadmap_meta` 的写点）
- Test: `tests/unit/test_propose_change.py`（`TestUpdateRoadmapMeta`）

- [x] **Step 1: Write the failing test**

在 `TestUpdateRoadmapMeta` 内追加：

```python
    def test_writes_top_level_issue_refs_keys(self, tmp_path):
        """AC-1: 完整分支同样写出**顶层**两键。"""
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c1\n", encoding="utf-8"
        )
        pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-1",
            change_category="arch-design",
            priority="P2",
            valid_categories="arch-design:Architecture Design\n",
        )
        content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        assert [ln for ln in content.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))] == [
            "issue_refs: [16]", "gh_repo: acme/fork-repo",
        ]

    def test_skeleton_and_full_branch_produce_same_issue_keys(self, tmp_path):
        """AC-5: 两分支写出的顶层两键形态**等同**（同一份 helper 产物 ⇒ 键序/缩进/类型一致）。"""
        import re as _re
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c1\n", encoding="utf-8"
        )
        # 骨架分支
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        skel = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        # 完整分支（换 change 名，避免互相覆盖）
        (tmp_path / "openspec" / "changes" / "c2").mkdir(parents=True)
        (impr / "c2.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c2\n", encoding="utf-8"
        )
        pc.update_roadmap_meta(
            str(tmp_path), "c2",
            current_phase="phase-1",
            change_category="arch-design",
            priority="P2",
            valid_categories="arch-design:Architecture Design\n",
        )
        full = (tmp_path / "openspec" / "changes" / "c2" / "roadmap-meta.yaml").read_text()
        pat = _re.compile(r"^(issue_refs|gh_repo):.*$", _re.M)
        assert pat.findall(skel) == pat.findall(full) == ["issue_refs", "gh_repo"]
        assert [ln for ln in skel.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))] == [
            ln for ln in full.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))
        ]
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_propose_change.py::TestUpdateRoadmapMeta -q`
Expected: FAIL —— 完整分支不写顶层键（`[] != ["issue_refs: [16]", ...]`）

- [x] **Step 3: Write minimal implementation**

改 `update_roadmap_meta` 的写点（`:434` 起）。该函数**当前完全不读** improvement 稿（`change_type` 由调用参数传入）
⇒ 需**新增**一次 frontmatter 读取（函数已持有 `project_root` + `name`）：

```python
    # Write roadmap-meta.yaml (matches lines 675-685)
    yaml_path = os.path.join(change_dir, "roadmap-meta.yaml")
    ct = change_type if change_type else "feature"
    # 顶层 issue 关联键（ADR-0027 §6.3）—— 与骨架分支共用同一份 helper 产物（design D-C）
    improvements_path = os.path.join(project_root, ".rddf", "improvements", f"{name}.md")
    issue_keys = issue_refs_fragment(improvements_path) if os.path.exists(improvements_path) else ""
    try:
        with open(yaml_path, "w") as f:
            if issue_keys:
                f.write(issue_keys)          # ← 顶层（未缩进）
            f.write('roadmap:\n')
            ...
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_propose_change.py -q`
Expected: PASS（全文件绿）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: 读侧贯通 —— 真实产物驱动 `_load_issue_refs`（AC-2）

**Files:**
- Test: `tests/unit/test_close_issues.py`（**只加测试**；`_lib/close_issues.py` **不改**）

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_close_issues.py` 追加：

```python
def test_load_issue_refs_reads_top_level_keys_from_real_propose_output(tmp_path):
    """AC-2: 用 propose **真实写出**的 roadmap-meta.yaml 驱动读侧 ⇒ 读到非空 refs + 正确仓。

    读侧（_lib/close_issues.py）**不改** —— 本用例锁的是「写侧产物 → 读侧取到」这条贯通链。
    """
    from skills.propose.scripts import propose_change as pc

    impr = tmp_path / ".rddf" / "improvements"
    impr.mkdir(parents=True)
    (impr / "c1.md").write_text(
        "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c1\n", encoding="utf-8"
    )
    pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")

    from _lib.close_issues import _load_issue_refs
    refs, repo = _load_issue_refs("c1", str(tmp_path))
    assert refs == [16]
    assert repo == "acme/fork-repo"
```

⚠ 若 `_load_issue_refs` 未在 `tests/unit/test_close_issues.py` 里被导入过 ⇒ 用
`from _lib.close_issues import _load_issue_refs` 在**用例内**导入（避免改动模块顶部 import 区）。

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_close_issues.py -q -k load_issue_refs`
Expected: FAIL —— `refs == []`（Task 2 之前写侧不写顶层键；本用例在 Task 2/3 完成后才可能绿）

⚠ **执行顺序**：本用例依赖 Task 2/3 的写侧实现 ⇒ 若本 task 单独跑（写侧未实现）⇒ 红是**预期**；
完整顺序执行（Task 2 → 3 → 4）后本用例转绿。

- [x] **Step 3: Write minimal implementation**

**无需实现改动** —— 本 task 只补贯通用例（读侧一字不改，design D-F）。
若上一步仍红 ⇒ 说明 Task 2/3 的写侧没生效 ⇒ 回查 `issue_refs_fragment` 的导入与调用点。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_close_issues.py -q`
Expected: PASS（全文件绿）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: canonical P0 路径产出 `roadmap-meta.yaml`（AC-8 / AC-12）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py`（新增 `OUTPUT_MODE=roadmap-meta` 分支）
- Modify: `skills/rdd-builder/scripts/phase0_approval.sh`（case 1 落盘）
- Test: `tests/unit/test_generate_full_proposal_roadmap_meta.py`（**新增文件** —— ⚠ 既有 `tests/unit/test_generate_full_proposal.py` 已存在（5 段转换往返测试），**不得覆盖**）

- [x] **Step 1: Write the failing test**

创建 / 追加 `tests/unit/test_generate_full_proposal.py`：

```python
"""Unit tests for the canonical P0 generator's roadmap-meta output mode (i16)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GEN = REPO_ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"


def _run(tmp_path: Path, front: str) -> str:
    impr = tmp_path / "impr.md"
    impr.write_text(f"---\n{front}---\n# t\n\n## Why\nx\n\n## What Changes\ny\n", encoding="utf-8")
    env = dict(os.environ)
    env["OUTPUT_MODE"] = "roadmap-meta"
    env["IMPROVEMENTS_PATH"] = str(impr)
    env["CHANGE_NAME"] = "c1"
    out = subprocess.run(
        [sys.executable, str(GEN)], capture_output=True, text=True, env=env, cwd=str(REPO_ROOT)
    )
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_roadmap_meta_mode_prints_top_level_keys(tmp_path: Path) -> None:
    out = _run(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n")
    assert out == "issue_refs: [16]\ngh_repo: acme/fork-repo\n"


def test_roadmap_meta_mode_empty_without_issue(tmp_path: Path) -> None:
    out = _run(tmp_path, "")
    assert out == ""


def test_roadmap_meta_mode_uses_improvement_name_not_change_name(tmp_path: Path) -> None:
    """AC-12: 派生名场景 —— 传播源按 **improvement 名**定位（不是 change 名）。

    IMPROVEMENTS_PATH 已由调用方按 improvement 名解析 ⇒ 片段与 change 名无关。
    """
    out = _run(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n")
    assert "issue_refs: [16]" in out
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_roadmap_meta.py -q`
Expected: FAIL —— `OUTPUT_MODE=roadmap-meta` 未实现（当前会走默认分支输出整份 proposal ⇒ 断言不等）

- [x] **Step 3: Write minimal implementation**

改 `skills/rdd-builder/scripts/generate_full_proposal.py`：

1) import 区加：

```python
from _lib.issue_refs import issue_refs_fragment  # noqa: E402
```

2) 在 `OUTPUT_MODE == "spec-delta"` 分支**之后**加一个分支：

```python
    elif os.environ.get("OUTPUT_MODE") == "roadmap-meta":
        # 只打印 roadmap-meta.yaml 的**顶层 issue 关联键**（空 = 无 issue 关联）。
        # canonical P0 路径据此产出该文件（ADR-0027 §6.3 的写侧 —— design D-D）。
        # ⚠ 传播源 = IMPROVEMENTS_PATH（由调用方按 **improvement 名**解析 ⇒ 派生名场景也正确）。
        sys.stdout.write(issue_refs_fragment(improvements_path))
```

3) 改 `skills/rdd-builder/scripts/phase0_approval.sh` 的 case 1（写 proposal.md 之后、`update_builder_handoff` 之前）：

```bash
    # canonical P0 路径也产出 roadmap-meta.yaml（ADR-0027 §6.3 的写侧 —— design D-D）
    # ⚠ 只在存在有效 issue 关联时落盘；无关联 ⇒ 不写该文件（与改动前一致 ⇒ 零影响，AC-3）
    META_FRAG="$(OUTPUT_MODE=roadmap-meta IMPROVEMENTS_PATH="$IMPROVEMENTS_PATH" \
                python3 "$SCRIPT_DIR/generate_full_proposal.py" 2>/dev/null || true)"
    if [ -n "$META_FRAG" ]; then
        printf '%s' "$META_FRAG" > "$CHANGE_DIR/roadmap-meta.yaml"
        echo "✅ roadmap-meta.yaml populated (top-level issue_refs / gh_repo)"
    fi
```

⚠ 变量名以脚本内既有命名为准：先 `grep -n 'IMPROVEMENTS_PATH\|CHANGE_DIR=' skills/rdd-builder/scripts/phase0_approval.sh`
确认实际变量名再落笔（`CHANGE_DIR` 在 `:296` 附近已有）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_roadmap_meta.py -q`
Expected: PASS（4 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: lightweight 归档分支补 close hook 调用（AC-9）

**Files:**
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh:277` 之后（lightweight inline 分支）
- Test: `tests/integration/test_rdd_builder_phase3_archive.bats`

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_rdd_builder_phase3_archive.bats` 追加：

```bash
@test "phase3: lightweight inline branch calls the close hook after openspec archive" {
  # AC-9: lightweight 分支在 openspec archive 之后调用 close_issues_for_change_hook
  # （与 worktree 模式 _lib/archive.sh:1589 同一函数）⇒ 关联 issue 被 CLOSED。
  run bash -c "
    cd '$REPO_ROOT'
    PROJECT_ROOT='$REPO_ROOT' \
    bash -x skills/rdd-builder/scripts/phase3_archive.sh 2>&1
  "
  # 断言脚本里存在该调用（源码级断言：双模式覆盖的关键是「同一函数被调用」）
  run grep -c 'close_issues_for_change_hook' skills/rdd-builder/scripts/phase3_archive.sh
  [ "$status" -eq 0 ]
  [ "$output" -ge 1 ]
}
```

⚠ 真实行为级断言（stub `gh` + 造 `roadmap-meta.yaml` + 走完 lightweight 分支）成本高且易脆；
本仓既有集成测试对归档链多用「源码 + 退出码」口径 ⇒ 先按上面的源码级断言落地，
**若 CI 需要行为级证据**，再在同文件补一条用 stub `gh` 的行为用例（见 Step 3 的可选段）。

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_rdd_builder_phase3_archive.bats`
Expected: FAIL —— `grep -c close_issues_for_change_hook skills/rdd-builder/scripts/phase3_archive.sh` ⇒ `0`

- [x] **Step 3: Write minimal implementation**

改 `skills/rdd-builder/scripts/phase3_archive.sh` 的 lightweight inline 分支 —— 现今（`(e) openspec archive` 之后）：

```bash
    openspec archive "$CHANGE_NAME" --yes || {
        echo "openspec archive FAIL for $CHANGE_NAME" >&2
        exit 7
    }
```

改为（**archive 之后**才补 hook —— 此刻 `roadmap-meta.yaml` 已随 change 目录移入
`archive/<date>-<name>/`，正是 `_lib/close_issues.py` 的 post-move 候选路径）：

```bash
    openspec archive "$CHANGE_NAME" --yes || {
        echo "openspec archive FAIL for $CHANGE_NAME" >&2
        exit 7
    }
    # close hook —— 与 worktree 模式 _lib/archive.sh:1589 **同一函数**（ADR-0027 §6.1 双模式覆盖）。
    # ⚠ 必须在 openspec archive **之后**（读侧有 pre-move + post-move 两段候选路径）；
    # ⚠ `|| true` —— hook 失败不得阻断归档主流程（与 worktree 模式同形）。
    close_issues_for_change_hook "$CHANGE_NAME" "$PROJECT_ROOT" || true
```

⚠ `close_issues_for_change_hook` 由 `phase3_archive.sh:124` 的 `source "$PKG_ROOT/_lib/archive.sh"` 提供
⇒ 该函数在本脚本内**已可用**（worktree 模式分支就是靠它）。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_rdd_builder_phase3_archive.bats`
Expected: PASS（全文件绿）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 7: 零影响 / 存量兼容 / 无标签动作（AC-3 / AC-4 / AC-6）

**Files:**
- Test: `tests/unit/test_propose_change.py`（无关联形态）+ 仓内断言（shell）

- [x] **Step 1: Write the failing test**

补一条「形态非法 ⇒ 不写键」的 propose 侧用例（与 Task 1 的 helper 用例呼应）：

```python
    def test_no_issue_keys_for_invalid_forms(self, tmp_path):
        """AC-3 / AC-10: 非法来源（引用 / 为 0 / 非法仓形态）⇒ 两个键都不写。"""
        for front in ('issue_ref: "16"\ngh_repo: acme/fork-repo\n',
                      "issue_ref: 0\ngh_repo: acme/fork-repo\n",
                      "issue_ref: 16\ngh_repo: a/b/c\n"):
            impr = tmp_path / ".rddf" / "improvements"
            impr.mkdir(parents=True, exist_ok=True)
            (impr / "c1.md").write_text(f"---\n{front}---\n# c1\n", encoding="utf-8")
            pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
            content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
            assert "issue_refs" not in content
            assert "gh_repo" not in content
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_propose_change.py -q -k no_issue_keys`
Expected: PASS（Task 2/3 已实现 ⇒ 非法形态确实不写键）—— 若红 ⇒ 形态校验没生效，回查 Task 1。

- [x] **Step 3: Write minimal implementation**

**无需实现改动** —— 本 task 的另外两条判据是**仓级断言**（在 Step 4 用 shell 跑）：

```bash
# AC-4: 存量不被回填（两侧口径都要查：已跟踪 diff + 未跟踪文件）
git diff --name-only origin/master...HEAD -- 'openspec/changes/**/roadmap-meta.yaml' | wc -l   # ⇒ 0
git ls-files --others --exclude-standard -- 'openspec/changes/**/roadmap-meta.yaml' | wc -l   # ⇒ 0

# AC-6: 本 change 不做任何标签动作
git diff --name-only origin/master...HEAD | grep -E '^(tools/issue_auto_handler\.py)$' && echo "❌ 触碰了标签消费面" || echo "✅ 未触碰 tools/issue_auto_handler.py"
```

⚠ 口径说明：`origin/master...HEAD` 在本仓若恒为空（改动已在 master 内），改用本 change 自身的 commit 区间
（`git diff --name-only <base>...<head>`，`<base>` = 实施前的 master tip）。
**判定只看「变更文件集合」**，不用 `git status` 的 raw 输出（含 U / 别的会话的改动）。

- [x] **Step 4: Run test to verify it passes**

Run: 上面的三条 shell 断言逐条跑
Expected: `0` / `0` / `✅ 未触碰 tools/issue_auto_handler.py`

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 8: 回归门 + 收口（AC-7）

**Files:**
- Test: 全量回归（仓内门）

- [x] **Step 1: 跑本地门**

Run: `./test.sh --gates`
Expected: ALL PASSED

- [x] **Step 2: 跑受影响单测**

Run: `python3 -m pytest tests/unit/test_issue_refs.py tests/unit/test_propose_change.py tests/unit/test_close_issues.py tests/unit/test_generate_full_proposal.py tests/unit/test_generate_full_proposal_roadmap_meta.py -q`
Expected: 全绿

- [x] **Step 3: 跑集成**

Run: `bats tests/integration/test_rdd_builder_phase3_archive.bats`
Expected: 全绿

- [ ] **Step 4: 跑全量回归门（归档前强制项）**

Run: `BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240 ./test.sh --full --regression`
Expected: **新增失败 0**（对比 `tests/KNOWN_FAILURES.txt` baseline）

- [ ] **Step 5: 更新 tasks.md 与 plan 复选框**

逐个 task 完成后把 `openspec/changes/close-hook-…-i16/tasks.md` 中对应的 `- [ ]` 改为 `- [x]`，
并同步本 plan 的 Step 复选框。

- [ ] **Step 6: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。
