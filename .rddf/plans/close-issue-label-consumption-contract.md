# close-issue-label-consumption-contract Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让上游 issue-auto-handler 用**中性入队票据** `needs-proposal` 接纳人工撰写的 issue（不再要求谎称「自动产生」），同时消除「配额饥饿」静默失效与「摘标签即丢稿」竞态，并把消费（摘票）动作后置到 push 之后。

**Architecture:** `tools/issue_auto_handler.py` 引入代码侧单一真源常量 `_ENQUEUE_LABELS = ("needs-proposal", "auto-reported")`，候选集改为**两次独立 `gh issue list --label <one>` 查询后按 `number` 去重并全局升序**（禁逗号串——gh 的 `--label` 是 AND 语义）；拉取上限从 100 抬到 1000（取全在 `check_dedup` **之前**，消除配额饥饿）；单分支查询失败降级为「空集 + 可读诊断」而非炸整轮；来源注记改中性（不硬编码 `(auto-reported)`）；消费动作从 handler 内**移出**到 workflow 的 push 之后步骤，输入面 = 仓库中已落地的 `issue_ref` frontmatter 反查（幂等自愈，不依赖跨 run 丢失的 state）；workflow 侧 `cancel-in-progress: false` + commit 步骤 `if: always()`（单点失败不丢整批）。

**Tech Stack:** Python 3.11+（stdlib only：`argparse`/`json`/`subprocess`/`pathlib`/`dataclasses`）+ GitHub Actions YAML + pytest 8+（`monkeypatch`）+ `gh` CLI。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `tools/issue_auto_handler.py` | 入队标签单一真源常量、候选集并集查询（含零命中容错）、中性来源注记、失败捕获范围、CLI `--label` 多值化 |
| `.github/workflows/issue-auto-handler.yml` | 并发策略改 `cancel-in-progress: false`、commit 步骤 `if: always()`、push 后新增消费步骤（摘 `needs-proposal`） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_issue_auto_handler.py` | strict mock 夹具 + AC-1..AC-9 对应用例（AC 编号即用例编号，不与 ADR 的 V-* 混用） |

### 跨仓（配置仓 `~/.config/opencode`，M-2，须在 M-1 合入 master **之后**）

| File | Responsibility |
|---|---|
| `~/.config/opencode/scripts/lesson-mining-submit-issue.py` | `DEFAULT_LABELS` 切到含 `needs-proposal`、不含 `auto-reported` |
| `~/.config/opencode/commands/issue-to-improvement.md` | `gh issue create --label` 同步切到 `needs-proposal` |

---

## Pre-flight

- [ ] **Step 1: 确认基线测试通过**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py -q`
Expected: PASS（当前 12 passed）

- [ ] **Step 2: 确认 M-0 前置已完成（label `needs-proposal` 存在）**

Run: `gh api repos/chisuhua/rdd-workflow/labels --paginate --jq '.[].name'`
Expected: 输出含 `needs-proposal`
若**不含** ⇒ **停下**：M-0 未做时 `gh issue list --label needs-proposal` 必然非 0；虽然 Task 2 的容错设计保证「不炸整轮」，但 M-1 合入前必须先创建 label（否则新票据永远无候选）。

- [ ] **Step 3: 记录 M-0 证据（命令 + 输出 + 时间戳）**

创建 `openspec/changes/close-issue-label-consumption-contract/migration-evidence.md`（若已存在则追加），首节内容：

```markdown
# M-0 —— 预创建 label `needs-proposal`

- 时间戳（UTC）：<填 `date -u +%Y-%m-%dT%H:%M:%SZ` 的输出>
- 命令：`gh api repos/chisuhua/rdd-workflow/labels --paginate --jq '.[].name'`
- 输出（含 `needs-proposal` 的那几行）：
  ```
  <粘贴实际输出>
  ```
```

---

### Task 1: 入队标签单一真源常量 + 候选集并集查询（AC-1 / AC-8）

**Files:**
- Modify: `tools/issue_auto_handler.py:41-46`（常量区）、`:143-162`（`_fetch_open_reported`）、`:202-256`（`run`）
- Test: `tests/unit/test_issue_auto_handler.py`

- [ ] **Step 1: Write the failing test**

在 `tests/unit/test_issue_auto_handler.py` 的 `TestRunGates` 之后追加：

```python
class TestEnqueueLabelSet:
    """AC-1: 并集候选集 + 代码侧单一真源常量。"""

    def test_union_covers_both_labels_and_sorts_globally(self, fake_project: Path) -> None:
        """#1 仅 auto-reported、#2 仅 needs-proposal、#3 双标签 ⇒ 三者都进，且按 number 全局升序。"""
        issues = {
            "auto-reported": [{"number": 1}, {"number": 3}],
            "needs-proposal": [{"number": 2}, {"number": 3}],
        }
        label_args: list[str] = []

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                label = args[args.index("--label") + 1]
                label_args.append(label)
                return json.dumps([
                    {"number": n["number"], "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                    for n in issues.get(label, [])
                ])
            raise AssertionError(f"unexpected gh call: {args}")

        handler._run_gh = fake_gh
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )

        assert result.processed == [1, 2, 3]
        # 每次查询的 --label 值 ∈ 代码侧常量，且**不含逗号**（gh 的 --label 是 AND 语义）
        assert set(label_args) <= set(handler._ENQUEUE_LABELS)
        assert all("," not in v for v in label_args)
        # 两次独立查询（不是一次逗号串）
        assert len(label_args) == len(handler._ENQUEUE_LABELS)

    def test_constant_excludes_triage_label(self) -> None:
        """结构断言：triage-in-progress 是排除项，不得在入队集合内。"""
        assert "triage-in-progress" not in handler._ENQUEUE_LABELS

    def test_constant_is_subset_of_adr_d1_labels(self) -> None:
        """结构断言：常量 ⊆ ADR-0070 D1 表的全部标签。"""
        adr = (Path(handler.__file__).resolve().parents[1] / "docs" / "adr"
               / "ADR-0070-issue-queue-label-contract.md").read_text(encoding="utf-8")
        d1 = adr.split("**D1 —", 1)[1].split("**D2 —", 1)[0]
        table_labels = {
            row.split("|")[1].strip().strip("`")
            for row in d1.splitlines()
            if row.startswith("| `")
        }
        assert set(handler._ENQUEUE_LABELS) <= table_labels
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestEnqueueLabelSet -q`
Expected: FAIL —— `AttributeError: module 'tools.issue_auto_handler' has no attribute '_ENQUEUE_LABELS'`

- [ ] **Step 3: Write minimal implementation**

改 `tools/issue_auto_handler.py` 常量区（替换 `:43` 的 `_DEFAULT_LABEL`）：

```python
# 入队标签集合 = **代码侧单一真源**（AC-1：测试从本常量取值做断言，不硬编码字面量）。
# `needs-proposal` = 唯一对外入队票据（人工/agent 接入）；
# `auto-reported` = 来源/历史标签 + legacy 兼容入队分支（ADR-0070 D1，永不移除）；
# `triage-in-progress` 是**排除项**（D1：不得用作过滤条件）⇒ 刻意不在本集合内。
_ENQUEUE_LABELS: tuple[str, ...] = ("needs-proposal", "auto-reported")
```

把 `_fetch_open_reported`（`:143-162`）替换为容错的并集查询：

```python
def _fetch_branch(repo: str, label: str) -> List[Dict[str, Any]]:
    """查询单个入队标签分支；失败 ⇒ 空集 + 诊断（**不**炸整轮，AC-8）。"""
    try:
        raw = _run_gh(
            [
                "issue", "list",
                "--repo", repo,
                "--label", label,
                "--state", "open",
                "--json", "number,title,body,labels,url,createdAt",
                "--limit", str(_ENQUEUE_FETCH_LIMIT),
            ]
        )
    except (RuntimeError, OSError, ValueError) as exc:
        # label 不存在（M-0 未做）或 gh 失败 ⇒ 该分支空集 + 可读诊断，另一分支照常处理
        _DIAGNOSTICS.append(f"branch {label!r} unavailable: {exc}")
        return []
    try:
        issues = json.loads(raw)
    except json.JSONDecodeError as exc:
        _DIAGNOSTICS.append(f"branch {label!r} returned invalid JSON: {exc}")
        return []
    return list(issues)


def _fetch_candidates(repo: str) -> List[Dict[str, Any]]:
    """候选集 = 各入队标签分支的**并集**，按 number 全局升序（AC-1）。

    ⚠ 禁止把多标签用逗号串传给单个 `--label`（gh 的 --label 是 AND 语义 ⇒ 团灭队列且退出码 0）。
    """
    merged: Dict[int, Dict[str, Any]] = {}
    for label in _ENQUEUE_LABELS:
        for issue in _fetch_branch(repo, label):
            merged[int(issue["number"])] = issue
    return [merged[n] for n in sorted(merged)]
```

同时加两个模块级量：

```python
_ENQUEUE_FETCH_LIMIT = 1000   # 取全上限（AC-2：截断必须在 check_dedup **之前**不发生）
_DIAGNOSTICS: List[str] = []  # 本轮可读诊断（AC-8：label 不存在 ⇒ 空集 + 诊断，不炸整轮）
```

在 `run()` 中把 `issues = _fetch_open_reported(repo, label)` 改为：

```python
    _DIAGNOSTICS.clear()
    issues = _fetch_candidates(repo)
```

并把 `label` 参数保留但**不再**用于过滤（见 Task 5 的 CLI 改造；本步先保持签名不变，只是不再用它构造查询）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestEnqueueLabelSet -q`
Expected: PASS（3 passed）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。
如需在 execute 阶段逐任务 commit（不推荐），可设置 `COMMIT_IN_EXECUTE=yes`。

---

### Task 2: 配额饥饿 —— 取全在去重之前（AC-2）

**Files:**
- Modify: `tools/issue_auto_handler.py:220-236`（`run` 的候选集→G3 顺序）
- Test: `tests/unit/test_issue_auto_handler.py`

- [ ] **Step 1: Write the failing test**

```python
class TestFetchFullBeforeDedup:
    """AC-2: 拉取覆盖 open 候选全集后再 check_dedup + 应用每日上限。"""

    @staticmethod
    def _fake_gh_factory(branch_issues: dict[str, list[int]], limit_seen: list[int]):
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                label = args[args.index("--label") + 1]
                limit = int(args[args.index("--limit") + 1])
                limit_seen.append(limit)
                # fake **严格执行 --limit 截断语义**（形态 ①：取前 N 条）
                nums = branch_issues.get(label, [])[:limit]
                return json.dumps([
                    {"number": n, "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                    for n in nums
                ])
            raise AssertionError(f"unexpected gh call: {args}")
        return fake_gh

    def test_new_issue_beyond_old_100_window_is_not_starved(self, fake_project: Path) -> None:
        """#1-#101 已有 issue_ref 稿；#102 仅 needs-proposal、#103 仅 auto-reported ⇒ 两者都进处理。"""
        for n in range(1, 102):
            (fake_project / ".rddf" / "improvements" / f"old-i{n}.md").write_text(
                f"---\nissue_ref: {n}\ngh_repo: chisuhua/rdd-workflow\n---\n# old\n",
                encoding="utf-8",
            )
        branch = {
            "auto-reported": list(range(1, 102)) + [103],
            "needs-proposal": [102],
        }
        limit_seen: list[int] = []
        handler._run_gh = self._fake_gh_factory(branch, limit_seen)

        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            daily_max=1000,
            dry_run=True,
        )
        assert 102 in result.processed
        assert 103 in result.processed
        # 去重跳过不消耗每日上限：101 条跳过 + 2 条处理，总上限 1000 远未触顶
        assert result.daily_remaining == 1000 - len(result.processed)

    def test_symmetric_single_branch_over_limit(self, fake_project: Path) -> None:
        """对称 case：单分支 105 个 + 另一分支 1 个 ⇒ 仍不得饿死另一分支的 issue。"""
        branch = {
            "auto-reported": list(range(1, 106)),   # 单分支 105
            "needs-proposal": [200],                # 另一分支 1
        }
        limit_seen: list[int] = []
        handler._run_gh = self._fake_gh_factory(branch, limit_seen)

        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            daily_max=1000,
            dry_run=True,
        )
        assert 200 in result.processed
        # 请求的 limit 必须 > 105，否则单分支会被截断（**截断语义由 fake 严格执行**）
        assert all(lim > 105 for lim in limit_seen)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestFetchFullBeforeDedup -q`
Expected: FAIL —— `assert 102 in result.processed` 不成立（旧实现的 `--limit 100` 把 #102/#103 截掉了；单分支 case 下 `all(lim > 105 ...)` 亦不成立）

- [ ] **Step 3: Write minimal implementation**

Task 1 已把 `--limit` 改为 `_ENQUEUE_FETCH_LIMIT`（1000）⇒ 本步只需确认 `run()` 的**顺序**正确：`check_dedup` 必须在**已取全**的候选集上跑（当前 `run()` 里 `_is_issue_already_handled` 在循环体内、候选集已由 `_fetch_candidates` 一次性取全 ⇒ 顺序已对）。

唯一需要补的是**每日上限只作用于未处理子集**（AC-2 末句）：把 `run()` 中的上限判定从「按 `state["processed"]` 长度」改为「按**本轮已处理数**」：

```python
    processed_this_run = 0
    for issue in issues:
        num = int(issue["number"])
        gate3 = _gate_daily_cap(processed_this_run, daily_max)
        ...
        processed_this_run += 1
```

⚠ 注意：`state["processed"]` 是**跨 run** 的去重集合（今日已处理），而每日上限按**本轮**计（CI 无 `.rddf/state/` ⇒ 跨 run 无状态 ⇒ 上限实为**每 run**上限；AC-2 前置说明已注明该口径）。本步只改上限计数变量，`state["processed"]` 的跨 run 去重判定保持不变。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestFetchFullBeforeDedup -q`
Expected: PASS（2 passed）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: 零命中 / label 不存在 = 空集 + 诊断（AC-8）

**Files:**
- Modify: `tools/issue_auto_handler.py`（`_fetch_branch` 已含容错；本步补 CLI 可见诊断 + 两分支皆空退 0）
- Test: `tests/unit/test_issue_auto_handler.py`

- [ ] **Step 1: Write the failing test**

```python
class TestZeroResultAndMissingLabel:
    """AC-8: 零命中 / label 不存在 ⇒ 空集 + 可读诊断，**不**炸整轮。"""

    def test_one_branch_zero_result_other_branch_still_processed(self, fake_project: Path) -> None:
        branch = {"auto-reported": [{"number": 7}], "needs-proposal": []}
        handler._run_gh = TestFetchFullBeforeDedup._fake_gh_factory(
            {"auto-reported": [7], "needs-proposal": []}, []
        )
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == [7]
        assert result.failed == []

    def test_missing_label_yields_empty_set_with_diagnostic(self, fake_project: Path) -> None:
        """label 不存在 ⇒ gh 非 0 ⇒ 该分支空集 + 诊断；另一分支照常处理。"""
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                label = args[args.index("--label") + 1]
                if label == "needs-proposal":
                    raise RuntimeError("label not found")
                return json.dumps([
                    {"number": 5, "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                ])
            raise AssertionError(f"unexpected gh call: {args}")

        handler._run_gh = fake_gh
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == [5]
        assert result.failed == []
        assert any("needs-proposal" in d for d in handler._DIAGNOSTICS)

    def test_both_branches_empty_exits_zero(self, fake_project: Path, capsys) -> None:
        handler._run_gh = TestFetchFullBeforeDedup._fake_gh_factory({}, [])
        rc = handler.main([
            "--repo", "chisuhua/rdd-workflow",
            "--project-root", str(fake_project),
            "--allowlist", "chisuhua/rdd-workflow",
            "--dry-run",
        ])
        assert rc == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestZeroResultAndMissingLabel -q`
Expected: FAIL —— `handler._DIAGNOSTICS` 不存在（`AttributeError`）

- [ ] **Step 3: Write minimal implementation**

Task 1 已引入 `_DIAGNOSTICS` 与 `_fetch_branch` 的容错分支。本步补**诊断的可见性**（CLI 输出）与**两分支皆空退 0**：

在 `main()` 的 `_emit_json` / 摘要输出之前，加：

```python
    for diag in handler_diagnostics():
        print(f"⚠️  {diag}", file=sys.stderr)
```

并在 `tools/issue_auto_handler.py` 中加公开读取函数（供测试与 CLI 共用）：

```python
def handler_diagnostics() -> List[str]:
    """本轮可读诊断（AC-8：label 不存在 / gh 失败 ⇒ 空集 + 诊断，不炸整轮）。"""
    return list(_DIAGNOSTICS)
```

`main()` 返回值已是 `1 if result.failed else 0` ⇒ 两分支皆空 ⇒ `result.failed == []` ⇒ 退 0（无需改动）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestZeroResultAndMissingLabel -q`
Expected: PASS（3 passed）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: 中性来源注记（AC-5）+ 失败捕获范围补 TimeoutExpired（AC-4 ③）

**Files:**
- Modify: `tools/issue_auto_handler.py:128-136`（`_post_comment`）、`:248`（`except` 范围）、`:182-199`（`_handle_issue` 传 issue 上下文）
- Test: `tests/unit/test_issue_auto_handler.py`

- [ ] **Step 1: Write the failing test**

```python
class TestNeutralProvenance:
    """AC-5: 纯 needs-proposal 入队的 issue ⇒ 评论不含 auto-reported 字面量。"""

    def test_comment_is_neutral_for_needs_proposal_only_issue(self, fake_project: Path) -> None:
        issue = {
            "number": 31,
            "title": "manual analysis",
            "body": "body",
            "labels": [{"name": "needs-proposal"}],
            "html_url": "https://github.com/chisuhua/rdd-workflow/issues/31",
            "createdAt": "2026-12-29T00:00:00Z",
        }
        comments: list[str] = []

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([issue])
            if args[0] == "issue" and args[1] == "comment":
                comments.append(args[args.index("--body") + 1])
                return "ok"
            if args[0] == "issue" and args[1] == "edit":
                return "ok"
            raise AssertionError(f"unexpected gh call: {args}")

        handler._run_gh = fake_gh
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        assert result.processed == [31]
        assert len(comments) == 1
        body = comments[0]
        assert "chisuhua/rdd-workflow#31" in body
        assert "auto-reported" not in body      # **任意形态**都不许出现
        assert "(auto-reported)" not in body


class TestFailureIsolation:
    """AC-4 ③: 单点失败不炸穿整批（RuntimeError 与 TimeoutExpired 各一次）。"""

    @staticmethod
    def _two_issue_gh(fail_on: int, exc: Exception, comments: list[str]):
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([
                    {"number": 1, "title": "a", "body": "", "labels": [], "html_url": "", "createdAt": ""},
                    {"number": 2, "title": "b", "body": "", "labels": [], "html_url": "", "createdAt": ""},
                ])
            if args[0] == "issue" and args[1] == "comment":
                num = int(args[2])
                if num == fail_on:
                    raise exc
                comments.append(str(num))
                return "ok"
            if args[0] == "issue" and args[1] == "edit":
                return "ok"
            raise AssertionError(f"unexpected gh call: {args}")
        return fake_gh

    @pytest.mark.parametrize("exc", [
        RuntimeError("gh exploded"),
        subprocess.TimeoutExpired(cmd="gh", timeout=60),
    ])
    def test_single_failure_does_not_abort_batch(self, fake_project: Path, exc: Exception) -> None:
        comments: list[str] = []
        handler._run_gh = self._two_issue_gh(1, exc, comments)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        # run() 不崩溃逃逸
        assert [f["issue"] for f in result.failed] == [1]
        # 失败者不写 processed；后续 issue 仍被处理
        assert 1 not in result.processed
        assert 2 in result.processed
        # 已写 scaffold 文件仍在
        assert list((fake_project / ".rddf" / "improvements").glob("*-i1.md"))
```

同时在该测试文件顶部补 import：

```python
import subprocess
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestNeutralProvenance tests/unit/test_issue_auto_handler.py::TestFailureIsolation -q`
Expected: FAIL —— 中性注记用例因评论正文含 `(auto-reported)` 而红；`TimeoutExpired` 参数化用例因异常逃逸（`subprocess.TimeoutExpired` 不在捕获范围）而红

- [ ] **Step 3: Write minimal implementation**

改 `_post_comment`（`:128-136`）为中性来源 + 按实有标签渲染：

```python
def _post_comment(issue_num: int, gh_repo: str, proposal_name: str, labels: List[Dict[str, Any]]) -> None:
    """来源注记**中性**：不硬编码 `(auto-reported)`（AC-5 / ADR D6）。

    实有 `auto-reported` 标签时额外注明来源标签（取自 issue["labels"]，非硬编码）
    ⇒ 纯 `needs-proposal` 入队的人工 issue 不会在公开评论里被声明为「自动产生」。
    """
    source_labels = [
        str(lbl.get("name", "")) for lbl in (labels or []) if lbl.get("name")
    ]
    provenance = f"_Source issue: {gh_repo}#{issue_num}"
    if source_labels:
        provenance += f" (source labels: {', '.join(source_labels)})"
    body = (
        "🤖 **Auto-handled by rdd-workflow issue-auto-handler**\n\n"
        f"- Proposal scaffold: `.rddf/improvements/{proposal_name}.md`\n"
        "- Status: `proposed` — requires human review before implementation\n"
        "- Next: run `rdd-planner` to review + approve, then `rdd-builder` to execute\n\n"
        f"{provenance}"
    )
    _run_gh(["issue", "comment", str(issue_num), "--repo", gh_repo, "--body", body])
```

改 `_handle_issue`（`:182-199`）把 issue 的 labels 传下去：

```python
    _post_comment(issue_num, gh_repo, proposal_name, issue.get("labels") or [])
```

改 `run()` 的捕获范围（`:248`）：

```python
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
```

⚠ `subprocess.TimeoutExpired` 继承 `SubprocessError`（**不是** `OSError`）⇒ 必须显式列入，否则炸穿整批。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestNeutralProvenance tests/unit/test_issue_auto_handler.py::TestFailureIsolation -q`
Expected: PASS（3 passed：1 + 2 参数化）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: CLI `--label` 多值化 + `_DEFAULT_LABEL` 退役（AC-9）

**Files:**
- Modify: `tools/issue_auto_handler.py:268-303`（`main` 的 argparse 与 `run` 调用）
- Test: `tests/unit/test_issue_auto_handler.py`

- [ ] **Step 1: Write the failing test**

```python
class TestLabelCliContract:
    """AC-9: CLI 传入的标签集合 == `_ENQUEUE_LABELS`（本地手工跑与 CI 恒等）。"""

    def test_default_label_set_equals_constant(self, fake_project: Path) -> None:
        seen: list[str] = []
        handler._run_gh = TestFetchFullBeforeDedup._fake_gh_factory(
            {"auto-reported": [], "needs-proposal": []}, seen
        )
        handler.main([
            "--repo", "chisuhua/rdd-workflow",
            "--project-root", str(fake_project),
            "--allowlist", "chisuhua/rdd-workflow",
            "--dry-run",
        ])
        assert set(seen) == set(handler._ENQUEUE_LABELS)

    def test_repeated_label_flag_overrides_set(self, fake_project: Path) -> None:
        seen: list[str] = []
        handler._run_gh = TestFetchFullBeforeDedup._fake_gh_factory(
            {"needs-proposal": [], "auto-reported": []}, seen
        )
        handler.main([
            "--repo", "chisuhua/rdd-workflow",
            "--project-root", str(fake_project),
            "--allowlist", "chisuhua/rdd-workflow",
            "--label", "needs-proposal",
            "--dry-run",
        ])
        assert seen == ["needs-proposal"]

    def test_default_label_constant_retired(self) -> None:
        """`_DEFAULT_LABEL` 不再作过滤默认值（ADR D1 定的是集合）。"""
        assert not hasattr(handler, "_DEFAULT_LABEL")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestLabelCliContract -q`
Expected: FAIL —— `hasattr(handler, "_DEFAULT_LABEL")` 为 True（未退役）/ `--label` 仍是单值

- [ ] **Step 3: Write minimal implementation**

改 `main()` 的 argparse（`:279`）：

```python
    parser.add_argument(
        "--label",
        action="append",
        dest="labels",
        default=None,
        help=(
            "入队标签过滤（可重复；缺省 = 全部入队标签 "
            f"{','.join(_ENQUEUE_LABELS)}）"
        ),
    )
```

改 `main()` 的 `run(...)` 调用：

```python
    labels = args.labels if args.labels else list(_ENQUEUE_LABELS)
    result = run(
        repo=args.repo,
        project_root=Path(args.project_root),
        labels=labels,
        allowlist=args.allowlist,
        daily_max=args.daily_max,
        dry_run=args.dry_run,
    )
```

改 `run()` 的签名与候选集查询：

```python
def run(
    *,
    repo: str,
    project_root: Path,
    labels: Optional[List[str]] = None,
    allowlist: str = "",
    daily_max: int = _DEFAULT_DAILY_MAX,
    dry_run: bool = False,
) -> RunResult:
    ...
    _DIAGNOSTICS.clear()
    issues = _fetch_candidates(repo, labels)
```

改 `_fetch_candidates` / `_fetch_branch` 接受标签集合：

```python
def _fetch_candidates(repo: str, labels: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """候选集 = 各入队标签分支的**并集**，按 number 全局升序（AC-1 / AC-9）。"""
    use = list(labels) if labels else list(_ENQUEUE_LABELS)
    merged: Dict[int, Dict[str, Any]] = {}
    for label in use:
        for issue in _fetch_branch(repo, label):
            merged[int(issue["number"])] = issue
    return [merged[n] for n in sorted(merged)]
```

删除 `_DEFAULT_LABEL` 常量（`:43`）—— 由 `_ENQUEUE_LABELS` 取代。

⚠ **兼容性**：既有单测直接调 `run(...)` 而不传 `label`/`labels` ⇒ 缺省走 `_ENQUEUE_LABELS` 全集 ⇒ 旧用例里 `fake_gh` 对 `issue list` 返回固定列表仍成立（两个分支都返回同一批 ⇒ 去重后仍按 number 升序）⇒ 旧用例应仍绿；若某旧用例依赖「只查一个分支」，按新语义调整该用例的 fake（**不**改断言语义）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py -q`
Expected: PASS（全文件绿）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: strict mock 夹具 + dry-run 零写断言（AC-7）

**Files:**
- Modify: `tests/unit/test_issue_auto_handler.py`（夹具层）

- [ ] **Step 1: Write the failing test**

```python
class TestStrictMock:
    """AC-7: fake gh 对 `issue list` 之外的调用直接 raise；dry-run 零远端写 + 零 state 落盘。"""

    def test_strict_mock_raises_on_non_list_call(self, fake_project: Path) -> None:
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([])
            raise AssertionError(f"unexpected gh call: {args}")

        handler._run_gh = fake_gh
        # 两个分支都返回空 ⇒ 无任何远端写调用 ⇒ 不触发 strict raise
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == []

    def test_dry_run_makes_no_remote_writes_and_no_state(self, fake_project: Path) -> None:
        calls: list[list[str]] = []

        def fake_gh(args: list[str]) -> str:
            calls.append(args)
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([
                    {"number": 42, "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                ])
            raise AssertionError(f"unexpected gh call: {args}")

        handler._run_gh = fake_gh
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == [42]
        assert not [c for c in calls if c[1] in ("edit", "comment")]
        assert not (fake_project / ".rddf" / "state" / ".issue-auto-handler.json").exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestStrictMock -q`
Expected: 第二个用例 FAIL —— 旧实现的 `fake_gh` 对非 `issue list` 调用静默返回 `"{}"`（不 raise），且 dry-run 路径下 `state` 落盘行为未隔离（若实现改动不完整会红）

- [ ] **Step 3: Write minimal implementation**

本步是**测试基线收紧**，不是生产代码改动：

1. 把文件里**所有**旧 `fake_gh` 闭包统一改为 strict 形态：

```python
def fake_gh(args: list[str]) -> str:
    if args[0] == "issue" and args[1] == "list":
        return json.dumps([...])
    raise AssertionError(f"unexpected gh call: {args}")
```

对确实需要远端写（comment / edit）的用例（`TestHappyPath::test_l2_full_flow`、Task 4 的用例）显式放行那两类调用，其余一律 raise：

```python
def fake_gh(args: list[str]) -> str:
    if args[0] == "issue" and args[1] == "list":
        return json.dumps([issue])
    if args[0] == "issue" and args[1] in ("comment", "edit"):
        return "ok"
    raise AssertionError(f"unexpected gh call: {args}")
```

2. 把旧 `test_daily_cap_respected` 里返回 `"{}"` 的兜底去掉（strict 化）。

3. 把 `TestRunGates::test_repo_not_allowlisted_short_circuits` 里对 `_run_gh` 的整体替换保留（它断言 allowlist 拒绝时**完全不调** `_run_gh`）—— 但须改为 `monkeypatch.setattr` 形态，避免污染其它用例（当前实现直接赋值 `handler._run_gh`，会**跨用例泄漏**）：

```python
    def test_repo_not_allowlisted_short_circuits(
        self, fake_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def boom(_args: list[str]) -> str:
            raise AssertionError("_run_gh must not be called when allowlist rejects")
        monkeypatch.setattr(handler, "_run_gh", boom)
        ...
```

⚠ **跨用例泄漏是本步的核心收益**：旧的直接赋值写法让某个用例的 fake 泄漏到后续用例 ⇒ 假绿。全部改 `monkeypatch.setattr` 后，pytest 会在用例结束后自动还原。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py -q`
Expected: PASS（全文件绿）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 7: 溯源独立断言（AC-6）

**Files:**
- Test: `tests/unit/test_issue_auto_handler.py`

- [ ] **Step 1: Write the failing test**

```python
class TestProvenanceIndependence:
    """AC-6: 溯源指针不依赖标签存活（frontmatter + suggestions 来源列）。"""

    def test_scaffold_frontmatter_and_suggestions_source_column(self, fake_project: Path) -> None:
        issue = {
            "number": 77,
            "title": "manual issue",
            "body": "body",
            "labels": [{"name": "needs-proposal"}],
            "html_url": "https://github.com/chisuhua/rdd-workflow/issues/77",
            "createdAt": "2026-12-29T00:00:00Z",
        }

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([issue])
            return "ok"

        handler._run_gh = fake_gh
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        assert result.processed == [77]

        scaffold = list((fake_project / ".rddf" / "improvements").glob("*-i77.md"))
        assert len(scaffold) == 1
        text = scaffold[0].read_text(encoding="utf-8")
        assert re.search(r"^issue_ref: 77$", text, re.MULTILINE)
        assert re.search(r"^gh_repo: chisuhua/rdd-workflow$", text, re.MULTILINE)

        suggestions = (fake_project / "improvement-suggestions.md").read_text(encoding="utf-8")
        assert "chisuhua/rdd-workflow#77" in suggestions   # 来源列含 issue 号
```

补 import：`import re`。

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestProvenanceIndependence -q`
Expected: PASS（当前实现已满足 ⇒ 该用例**立即绿**；它锁定的是**不回归**——后续 Task 8/9 若误引入「摘标签即丢溯源」会红）

- [ ] **Step 3: Write minimal implementation**

无需生产代码改动（本用例是回归锁）。若 `re` 未导入则补：

```python
import re
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestProvenanceIndependence -q`
Expected: PASS（1 passed）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 8: workflow —— 并发不抢占 + commit 步骤 always() + push 后消费步骤（AC-3 / AC-4 ①②）

**Files:**
- Modify: `.github/workflows/issue-auto-handler.yml:14-16`（concurrency）、`:40-51`（commit 步骤）
- Test: `tests/unit/test_issue_auto_handler.py`（YAML 静态断言）

- [ ] **Step 1: Write the failing test**

```python
class TestWorkflowContract:
    """AC-3 / AC-4 ①②: workflow 的并发策略、commit 条件、消费步骤位置。"""

    @staticmethod
    def _workflow_text() -> str:
        path = Path(handler.__file__).resolve().parents[1] / ".github" / "workflows" / "issue-auto-handler.yml"
        return path.read_text(encoding="utf-8")

    def test_cancel_in_progress_is_false(self) -> None:
        import yaml  # type: ignore[import-not-found]
        wf = yaml.safe_load(self._workflow_text())
        assert wf["concurrency"]["cancel-in-progress"] is False

    def test_commit_step_condition_is_evaluable_whitelist(self) -> None:
        import yaml  # type: ignore[import-not-found]
        wf = yaml.safe_load(self._workflow_text())
        steps = wf["jobs"]["auto-handle"]["steps"]
        commit = next(s for s in steps if "Commit auto-generated proposals" in str(s.get("name", "")))
        cond = str(commit.get("if", "")).strip()
        assert cond != "success()"                     # **不接受** success()（失败即丢整批）
        assert any(w in cond for w in ("always()", "!cancelled()", "success() || failure()"))

    def test_consume_step_is_after_push_step(self) -> None:
        import yaml  # type: ignore[import-not-found]
        wf = yaml.safe_load(self._workflow_text())
        steps = wf["jobs"]["auto-handle"]["steps"]
        names = [str(s.get("name", "")) for s in steps]
        push_idx = next(i for i, n in enumerate(names) if "Commit auto-generated proposals" in n)
        consume_idx = next(
            i for i, n in enumerate(names)
            if "Consume needs-proposal" in n
        )
        assert consume_idx > push_idx
```

⚠ 若 `yaml` 模块不可用，改用文本断言（不新增依赖）：

```python
    def test_cancel_in_progress_is_false(self) -> None:
        text = self._workflow_text()
        assert "cancel-in-progress: false" in text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestWorkflowContract -q`
Expected: FAIL —— `cancel-in-progress` 仍为 `true`；`Consume needs-proposal` 步骤不存在

- [ ] **Step 3: Write minimal implementation**

改 `.github/workflows/issue-auto-handler.yml`：

并发段（`:14-16`）：

```yaml
concurrency:
  group: issue-auto-handler-${{ github.ref }}
  # 不抢占在途 run（ADR-0070 D4）：`labeled` 事件会触发新 run，
  # `cancel-in-progress: true` 会取消在途写实例 ⇒ 其稿可能未 push 即丢失。
  # push 前的防重改由「串行 + 下一轮 fresh checkout 上的 check_dedup」承担。
  cancel-in-progress: false
```

commit 步骤（`:40-51`）改名为「Commit auto-generated proposals」并加条件 + 新增消费步骤：

```yaml
      - name: Commit auto-generated proposals
        # 单点失败（_post_comment 抛 RuntimeError / subprocess.TimeoutExpired）
        # **不得**阻断本批已生成 scaffold 的 commit/push ⇒ 条件 ∈ 可求值白名单，
        # **不是** `success()`（那正是丢整批的根因）。
        if: always()
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          if ! git diff --quiet -- .rddf/improvements/ .rddf/improvement-suggestions.md; then
            git add .rddf/improvements/ .rddf/improvement-suggestions.md
            git commit -m "chore(proposals): auto-generate proposal scaffolds from auto-reported issues"
            git pull --rebase --autostash origin master
            git push
          else
            echo "no proposal changes to commit"
          fi

      - name: Consume needs-proposal tickets (post-push)
        # 消费（摘 needs-proposal）**必须在 push 之后**（ADR-0070 D4）：
        # push 前摘票 ⇒ 已摘票但稿未 push ⇒ 稿永久丢失。
        # 输入面 = 仓库中**已落地**的 issue_ref frontmatter 反查（幂等自愈，
        # 不依赖跨 run 丢失的 .rddf/state/）⇒ 上轮摘票失败的 issue 本轮也能补摘。
        # ⚠ 本步骤**不得**移除 auto-reported（来源标签，永不移除）。
        if: always()
        run: |
          python3 tools/issue_auto_handler.py \
            --repo "${{ github.repository }}" \
            --consume-tickets
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestWorkflowContract -q`
Expected: PASS（3 passed）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 9: 消费子命令（`--consume-tickets`）—— 后置摘票 + 输入面（AC-3 ②③④）

**Files:**
- Modify: `tools/issue_auto_handler.py`（新增 `_consume_tickets` + CLI 分支）
- Test: `tests/unit/test_issue_auto_handler.py`

- [ ] **Step 1: Write the failing test**

```python
class TestConsumeTickets:
    """AC-3 ②③④: handler 阶段**不发** --remove-label needs-proposal；消费输入面显式存在。"""

    def test_handler_phase_never_removes_needs_proposal(self, fake_project: Path) -> None:
        issue = {
            "number": 88,
            "title": "manual issue",
            "body": "body",
            "labels": [{"name": "needs-proposal"}],
            "html_url": "",
            "createdAt": "",
        }
        gh_calls: list[list[str]] = []

        def fake_gh(args: list[str]) -> str:
            gh_calls.append(args)
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([issue])
            return "ok"

        handler._run_gh = fake_gh
        run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        # write_scaffold / _handle_issue 阶段不发摘票命令
        assert not [c for c in gh_calls if "--remove-label" in c]
        # 全程从不出现 --remove-label auto-reported（来源标签永不移除）
        assert not [c for c in gh_calls if "auto-reported" in c and "--remove-label" in c]

    def test_consume_removes_only_tickets_with_landed_scaffold(self, fake_project: Path) -> None:
        """消费输入面 = 已落地的 issue_ref frontmatter 反查。"""
        # #100 有已落地稿 ⇒ 摘票；#200 无稿 ⇒ 不摘
        (fake_project / ".rddf" / "improvements" / "old-i100.md").write_text(
            "---\nissue_ref: 100\ngh_repo: chisuhua/rdd-workflow\n---\n# old\n",
            encoding="utf-8",
        )
        removes: list[int] = []

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([
                    {"number": 100, "title": "t", "body": "", "labels": [{"name": "needs-proposal"}],
                     "html_url": "", "createdAt": ""},
                    {"number": 200, "title": "t", "body": "", "labels": [{"name": "needs-proposal"}],
                     "html_url": "", "createdAt": ""},
                ])
            if args[0] == "issue" and args[1] == "edit":
                num = int(args[2])
                if "--remove-label" in args:
                    removes.append(num)
                return "ok"
            raise AssertionError(f"unexpected gh call: {args}")

        handler._run_gh = fake_gh
        result = handler.consume_tickets(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
        )
        assert result.removed == [100]
        assert 200 not in removes
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestConsumeTickets -q`
Expected: FAIL —— `AttributeError: module 'tools.issue_auto_handler' has no attribute 'consume_tickets'`

- [ ] **Step 3: Write minimal implementation**

在 `tools/issue_auto_handler.py` 新增消费实现（放在 `run()` 之后）：

```python
@dataclass
class ConsumeResult:
    removed: List[int] = field(default_factory=list)
    skipped: List[Dict[str, Any]] = field(default_factory=list)
    failed: List[Dict[str, Any]] = field(default_factory=list)


def _landed_issue_refs(project_root: Path) -> set[int]:
    """仓库中**已落地**的 issue 号集合（按 frontmatter `issue_ref` 反查）。

    这是消费步骤的**输入面**（AC-3 ④）：不依赖内存 / `.rddf/state/`（CI 跨 run 无状态）
    ⇒ 摘票失败后下一轮仍能补摘（幂等自愈），且覆盖被 `check_dedup` 跳过的 issue。
    """
    refs: set[int] = set()
    improvements_dir = project_root / ".rddf" / "improvements"
    if not improvements_dir.is_dir():
        return refs
    for path in improvements_dir.glob("*.md"):
        try:
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines()[:12]:
                m = re.match(r"^issue_ref:\s*(\d+)\s*$", line)
                if m:
                    refs.add(int(m.group(1)))
                    break
        except OSError:
            continue
    return refs


def consume_tickets(*, repo: str, project_root: Path) -> ConsumeResult:
    """消费入队票据（摘 `needs-proposal`）—— **仅**在 push 成功后由 workflow 调用。

    - 摘票对象 = 「仍带 needs-proposal 的 open issue」∩「仓库中已有 issue_ref 稿」
      （覆盖上轮摘票失败 / dedup 跳过的 issue ⇒ 不挂队列反复被扫）；
    - **永不**移除 `auto-reported`（来源标签，ADR D1）；
    - 自身失败（`gh issue edit` 非 0）⇒ 记失败、**不崩 job**、不写 state["processed"]。
    """
    result = ConsumeResult()
    landed = _landed_issue_refs(project_root)
    issues = _fetch_candidates(repo, ["needs-proposal"])
    for issue in issues:
        num = int(issue["number"])
        if num not in landed:
            result.skipped.append({"issue": num, "reason": "no landed scaffold"})
            continue
        try:
            _run_gh([
                "issue", "edit", str(num),
                "--repo", repo,
                "--remove-label", "needs-proposal",
            ])
            result.removed.append(num)
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
            result.failed.append({"issue": num, "reason": str(exc)})
    return result
```

补 import：`import re`。

CLI 分支（`main()` 内，`--consume-tickets` 为独立模式）：

```python
    parser.add_argument(
        "--consume-tickets",
        action="store_true",
        help="消费入队票据（摘 needs-proposal）—— 由 workflow 在 push 之后调用",
    )
```

并在 `main()` 里（`args.dry_run` 处理之前）分流：

```python
    if args.consume_tickets:
        result = consume_tickets(
            repo=args.repo,
            project_root=Path(args.project_root),
        )
        if args.json_out:
            print(json.dumps({
                "removed": result.removed,
                "skipped": result.skipped,
                "failed": result.failed,
            }, ensure_ascii=False, indent=2))
        else:
            print(
                f"removed={len(result.removed)} skipped={len(result.skipped)} "
                f"failed={len(result.failed)}"
            )
        # 消费失败**不**让 job 崩（票保留 ⇒ 下一轮补摘）
        return 0
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_auto_handler.py::TestConsumeTickets -q`
Expected: PASS（2 passed）

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 10: 跨仓 M-2 —— 配置仓写入方切换（**须在 M-1 合入 master 之后**）

**Files:**
- Modify: `~/.config/opencode/scripts/lesson-mining-submit-issue.py`（`DEFAULT_LABELS`）
- Modify: `~/.config/opencode/commands/issue-to-improvement.md`（`gh issue create --label`）
- Create: `openspec/changes/close-issue-label-consumption-contract/migration-evidence.md`（M-2 证据）

- [ ] **Step 1: Verify M-1 已合入 master（硬门，顺序颠倒即静默漏接）**

Run: `git -C /workspace/main/rdd-workflow fetch origin master && git -C /workspace/main/rdd-workflow show origin/master:tools/issue_auto_handler.py | grep -c "_ENQUEUE_LABELS"`
Expected: 输出 ≥ 1
若输出 0 ⇒ **停下**：M-2 必须晚于 M-1（否则新人工 issue 只带 `needs-proposal` ⇒ CI 只认 `auto-reported` ⇒ 永不建稿且退出码 0）。

- [ ] **Step 2: Write the failing test（配置仓侧）**

在配置仓 `~/.config/opencode` 运行既有测试（若该仓有针对 lesson-mining 的用例）：

Run: `cd ~/.config/opencode && bun test tests/ 2>&1 | tail -20`
Expected: 改动前全绿（基线）

- [ ] **Step 3: Write minimal implementation**

改 `~/.config/opencode/scripts/lesson-mining-submit-issue.py` 的 `DEFAULT_LABELS`：

```python
# 2026-12-29（ADR-0070 M-2）：入队票据改为 `needs-proposal`，
# **不含** `auto-reported`（那是来源/历史标签 + legacy 兼容入队分支，永不移除）。
DEFAULT_LABELS = "needs-proposal,manual,needs-triage"
```

改 `~/.config/opencode/commands/issue-to-improvement.md` 的 `gh issue create --label`：

```
--label needs-proposal,manual,needs-triage
```

⚠ **顺序硬门**：本步**只在 M-1 合入 master 后**执行。

- [ ] **Step 4: Run test to verify it passes**

Run: `cd ~/.config/opencode && bun test tests/ 2>&1 | tail -20`
Expected: 全绿

并核对 dry-run 输出的 labels 串：

Run: `python3 ~/.config/opencode/scripts/lesson-mining-submit-issue.py --md <含候选行的 md> --date 2026-12-29 --since 2026-12-01 --dry-run`
Expected: 输出的 `labels:` 含 `needs-proposal` 且**不含** `auto-reported`

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；配置仓的变更在**配置仓**内单独提交。

---

### Task 11: 迁移证据落盘 + 存量核对 + 回归门（AC-10..AC-13）

**Files:**
- Create/Modify: `openspec/changes/close-issue-label-consumption-contract/migration-evidence.md`
- Test: 语料相关用例显式单列（AC-13）

- [ ] **Step 1: 记录 M-1 证据**

在 `migration-evidence.md` 追加 M-1 节：

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
git -C /workspace/main/rdd-workflow show origin/master:tools/issue_auto_handler.py | grep -n "_ENQUEUE_LABELS"
git -C /workspace/main/rdd-workflow show origin/master:.github/workflows/issue-auto-handler.yml | grep -n "cancel-in-progress\|if: always()\|Consume needs-proposal"
```

Expected: 三条命令的输出 + 时间戳全部写入证据文件。

- [ ] **Step 2: 记录 M-2 证据**

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
python3 ~/.config/opencode/scripts/lesson-mining-submit-issue.py --md <md> --date 2026-12-29 --since 2026-12-01 --dry-run
grep -n "needs-proposal" ~/.config/opencode/commands/issue-to-improvement.md
```

Expected: 输出含 `labels:` 串（含 `needs-proposal` 不含 `auto-reported`）+ 命令行含 `needs-proposal`。

- [ ] **Step 3: 记录调度器覆盖项的人工审计（M-2 子项，无仓内文件载体）**

列出实际调度命令清单并**人工确认**无 `--labels auto-reported` 覆盖：

```bash
grep -rn "lesson-mining-submit-issue" ~/.config/opencode/ --include=*.json --include=*.md --include=*.sh 2>/dev/null | grep -v "^.*\.git/"
```

Expected: 清单写入证据文件 + 一行人工确认结论（**该子项不计入 CI 门**，见 AC-11）。

- [ ] **Step 4: 记录 M-3 存量核对（AC-12，同刻快照口径）**

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
gh issue list --repo chisuhua/rdd-workflow --state open --label auto-reported --json number > /tmp/opencode/old_open.json
gh issue list --repo chisuhua/rdd-workflow --state open --label needs-proposal --json number > /tmp/opencode/c_open_now.json
```

比较（判据 `Old_open ∩ C_open_now ⊆ C`）：

```bash
python3 - <<'PY'
import json
old = {i["number"] for i in json.load(open("/tmp/opencode/old_open.json"))}
now = {i["number"] for i in json.load(open("/tmp/opencode/c_open_now.json"))}
c = old | now
missing = (old & now) - c
print("Old_open =", sorted(old))
print("C_open_now =", sorted(now))
print("violations (Old_open ∩ C_open_now \\ C) =", sorted(missing))
assert not missing, f"存量漏接：{sorted(missing)}"
print("OK: Old_open ∩ C_open_now ⊆ C")
PY
```

Expected: `violations` 为空 + `OK: ...`

- [ ] **Step 5: 跑回归门（AC-13）**

Run: `./test.sh --gates`
Expected: ALL PASSED

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py tests/unit/test_generate_full_proposal_why_length.py -q`
Expected: 全绿

Run: `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py && git diff --stat tests/fixtures/proposals_corpus_snapshot.json`
Expected: 本 change 未新增/修改 improvement ⇒ 快照**无变化**（若本 change 新增了 improvement，则快照须含该条）

Run（配置仓侧）：`cd ~/.config/opencode && bun test tests/ && bash scripts/check-upstream-anchors.sh`
Expected: 全绿 + anchors OK

Run（上游全量）：`./test.sh --full --regression`
Expected: 无新增失败（对比 `tests/KNOWN_FAILURES.txt` baseline）

- [ ] **Step 6: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 12: AC-14 边界自检 + 收口

**Files:**
- Test: 变更文件集合自检（shell）

- [ ] **Step 1: 断言本 change 未触碰 i16 三个实现面**

Run:
```bash
cd /workspace/main/rdd-workflow
git diff --name-only origin/master...HEAD | grep -E '^(skills/propose/scripts/propose_change\.py|skills/rdd-builder/scripts/generate_full_proposal\.py|skills/rdd-builder/scripts/phase3_archive\.sh)$' && echo "❌ 触碰了 i16 实现面" || echo "✅ 未触碰 i16 三个实现面"
```
Expected: `✅ 未触碰 i16 三个实现面`

- [ ] **Step 2: 断言共享快照 fixture 不在排除清单内（且已刷新）**

Run: `git diff --name-only origin/master...HEAD | grep 'tests/fixtures/proposals_corpus_snapshot.json' || echo "(本 change 未改动语料快照 —— 若未新增/修改 improvement 则正确)"`
Expected: 本 change 未新增 improvement ⇒ 快照无变化（若 Task 11 Step 5 的刷新产生了变化，说明有 improvement 被改动 ⇒ 须核对来源）

- [ ] **Step 3: 全量验收自检**

Run: `./test.sh --gates && ./test.sh --quick`
Expected: ALL PASSED

- [ ] **Step 4: 更新 tasks.md 勾选状态**

逐个 task 完成后把 `openspec/changes/close-issue-label-consumption-contract/tasks.md` 中对应的 `- [ ]` 改为 `- [x]`。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。
