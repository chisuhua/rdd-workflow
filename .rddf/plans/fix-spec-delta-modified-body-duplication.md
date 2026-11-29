# fix-spec-delta-modified-body-duplication Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 MODIFIED delta 的 requirement 正文 = **作者正文**（不再与主 spec 旧正文拼接），并补上能分辨这两种形态的断言。

**Architecture:** `_compose_modified` 的 `header` 来自 `_split_scenarios`，它含「标题 + 旧正文」；修法是把 header 收敛到**只取 `### Requirement:` 标题行**，作者正文替换旧正文。场景守恒分支（同名替换 / 未提及保留 / 缺失报错）一律不动。本 change 自己的 delta 在实现之后用**修好的**生成器产出（顺序约束，见 design D-3）。

**Tech Stack:** python 3.12（pytest）、openspec 1.14.3、bash（门）。

**参考：** `openspec/changes/fix-spec-delta-modified-body-duplication/design.md`（D-1…D-6）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-builder/scripts/generate_full_proposal.py::_compose_modified` | MODIFIED 块的正文来源（**唯一实现改动**） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_spec_delta_generator_modified.py` | 新增「旧正文不得残留」断言 + fixture 用例；既有守恒用例保持绿 |

### Change artifacts（非 git 跟踪，`openspec_tracked=false`）

| File | Responsibility |
|---|---|
| `openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md` | 本 change 的 MODIFIED delta（Task 4 用修好的生成器产出） |
| `openspec/changes/fix-spec-delta-modified-body-duplication/.openspec.yaml` | Task 4 之后移除 `skip_specs: true` |

---

### Task 1: 复现用例（旧正文残留 ⇒ 红）

**Files:**
- Test: `tests/unit/test_spec_delta_generator_modified.py`

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_spec_delta_generator_modified.py` 末尾追加：

```python
#: 主 spec 该 requirement 的正文独有短语（用于断言「旧正文不得残留」）。
_OLD_BODY_PHRASE = "Corpus regression MUST be asserted by a checked-in"


def test_modified_body_is_author_body_not_main_spec_body() -> None:
    """MODIFIED 的 requirement 正文 = 作者正文；主 spec 的旧正文**不得**残留。

    回归背景：`_split_scenarios` 的 `header` 含「标题 + 旧正文」，旧实现直接拼 header
    ⇒ 输出 = 旧正文 + 作者正文 ⇒ 归档后 requirement 自相矛盾而 `openspec validate` 不报。
    """
    out = gen_fp.generate_spec_delta(
        _md("generator-scope-extraction", _TARGET_REQ), "probe"
    )
    assert _OLD_BODY_PHRASE not in out, (
        "旧正文被拼接进 MODIFIED 块（应为作者正文替换旧正文）:\n" + out[:600]
    )
    assert "系统 SHALL 以 golden snapshot 断言语料回归" in out, out
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_spec_delta_generator_modified.py::test_modified_body_is_author_body_not_main_spec_body -q --tb=short`
Expected: FAIL —— `_OLD_BODY_PHRASE` 仍在输出里（旧正文拼接）。

- [x] **Step 3: Write minimal implementation**

（本 task 只写测试；实现见 Task 2。）

- [x] **Step 4: Run test to verify it fails**

同上 —— 保持红，作为修复前基线。

- [x] **Step 5: Defer commit**

execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。

---

### Task 2: 修 `_compose_modified`（header 收敛到标题行）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py`（`_compose_modified`）

- [x] **Step 1: Write the failing test**

（复用 Task 1 的用例；本 task 不新增测试。）

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_spec_delta_generator_modified.py -q --tb=line`
Expected: 1 failed（Task 1 新用例）+ 其余绿。

- [x] **Step 3: Write minimal implementation**

把 `_compose_modified` 里 `out = [header, "", req["body"], ""]` 改成只取标题行：

```python
def _compose_modified(main_block: str, req: dict[str, str]) -> str:
    """MODIFIED 块 = 作者正文 + 按场景名保留/替代的既有 Scenario + 新增 Scenario。

    正文语义：**作者的正文替换**主 spec 的正文（`header` 只取 `### Requirement:` 标题行）。
    ⚠️ 旧实现把 `header`（含主 spec 旧正文）与作者正文拼在一起 ⇒ 归档后 requirement
    同时断言两套语义，而 `openspec validate` 不报（静默矛盾）。
    """
    header, existing = _split_scenarios(main_block)
    title = header.splitlines()[0].rstrip()
    if not title.startswith("### Requirement:"):
        raise ValueError(f"main spec 块的首行不是 requirement 标题：{title!r}")
    author_name = req["scenario"].strip()
    author_block = (
        f"#### Scenario: {author_name}\n\n"
        f"- **WHEN** {req['when']}\n"
        f"- **THEN** {req['then']}"
    )
    out = [title, "", req["body"], ""]
    matched = False
    for name, body in existing:
        if name == author_name:
            out += [author_block, ""]
            matched = True
        else:
            out += [body, ""]
    if not matched:
        out += [author_block, ""]
    return "\n".join(out).rstrip()
```

（其余函数一律不动：`_split_scenarios` / `assert_scenarios_conserved` / `generate_spec_delta`。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_spec_delta_generator_modified.py -q --tb=line`
Expected: 全绿（含既有的同名替换 / 缺失报错 / 版本分流用例 ⇒ AC2 不倒退）。

- [x] **Step 5: Defer commit**

---

### Task 3: 真实语料断言 + 变异守卫

**Files:**
- Test: `tests/unit/test_spec_delta_generator_modified.py`

- [x] **Step 1: Write the failing test**

追加一条用**已归档** improvement 的语料用例（design D-4：不用仍在演进的 improvement）：

```python
_ARCHIVED_IMPROVEMENT = (
    _ROOT / ".rddf" / "improvements" / "fix-commit-gate-generator-fake-green.md"
)
#: 该 improvement 要 modified 的 capability 主 spec 正文独有短语。
_COMMIT_GATE_OLD_PHRASE = "already exist"


def test_archived_corpus_has_no_old_body_leftover(monkeypatch) -> None:
    """真实语料（已归档 improvement）：MODIFIED 输出不得含主 spec 的旧正文短语。"""
    monkeypatch.setenv("PROJECT_ROOT", str(_ROOT))
    out = gen_fp.generate_spec_delta(
        _ARCHIVED_IMPROVEMENT.read_text(encoding="utf-8"), "probe"
    )
    assert _COMMIT_GATE_OLD_PHRASE not in out, (
        "旧正文残留（语料级）:\n" + out[:600]
    )
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_spec_delta_generator_modified.py -q --tb=line`
Expected: 若在 Task 2 **之前**跑 ⇒ FAIL；Task 2 之后 ⇒ PASS。

- [x] **Step 3: Write minimal implementation**

（无实现改动；本 task 是守卫。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_spec_delta_generator_modified.py -q --tb=line`
Expected: 全绿。

**变异（PR 证据，不进 AC checkbox）**：把 `title = header.splitlines()[0]` 改回 `title = header`
⇒ Task 1 与 Task 3 的用例必须变红；跑完 revert。

- [x] **Step 5: Defer commit**

---

### Task 4: 本 change 自己的 delta（用修好的生成器产出）

**Files:**
- Modify: `.rddf/improvements/fix-spec-delta-modified-body-duplication.md`（补 `**delta**` + `**语义要求**`）
- Create: `openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md`
- Modify: `openspec/changes/fix-spec-delta-modified-body-duplication/.openspec.yaml`（移除 `skip_specs`）

- [x] **Step 1: Write the failing test**

判据（可机判）：本 change 的 delta 文件存在，且**不含**主 spec 该 requirement 的旧正文短语。

```bash
test -f openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md
grep -c "MUST copy the target requirement from the main spec" \
  openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md
```

- [x] **Step 2: Run test to verify it fails**

Expected: 文件不存在（首个命令非 0）。

- [x] **Step 3: Write minimal implementation**

1. 在 improvement 的 `## 范围` 之前插入两行（载体）：

```markdown
**delta**: modified spec-delta-generator-fidelity
**语义要求**: spec-delta-modified-target | When an improvement declares that the change modifies an existing capability, the delta generator MUST emit `## MODIFIED Requirements` under `specs/<target-capability>/`, MUST render the requirement **body from the author's carrier** (the main spec's body is NOT copied into the delta), and MUST keep every scenario the main spec already declares — a same-named author scenario replaces that scenario's body, an unmentioned one is preserved verbatim, and a missing one is refused with a non-zero exit code naming it. | declared target yields a MODIFIED delta with the author's body | an improvement declares `delta: modified <capability>` and a main-spec requirement whose body differs from the author's | the delta generator renders the change-local spec delta | the delta is `## MODIFIED Requirements` under `specs/<capability>/`, its requirement body equals the author's body only, and every main-spec scenario is still present
```

2. 用**修好的**生成器产出 delta（同一守卫路径，不手写）：

```bash
PROJECT_ROOT="$PWD" python3 - <<'PY'
import sys, pathlib
sys.path.insert(0, "skills/rdd-builder/scripts")
import generate_full_proposal as g
src = pathlib.Path(".rddf/improvements/fix-spec-delta-modified-body-duplication.md").read_text()
print(g.delta_target_capability(src))
out = g.generate_spec_delta(src, "fix-spec-delta-modified-body-duplication")
p = pathlib.Path("openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md")
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(out + "\n", encoding="utf-8")
print("wrote", p)
PY
```

3. 移除 `.openspec.yaml` 的 `skip_specs: true`（已有 delta）。

- [x] **Step 4: Run test to verify it passes**

```bash
test -f openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md
grep -c "MUST copy the target requirement from the main spec" \
  openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md
# 期望：文件存在；旧正文短语命中 0
openspec validate --all
# 期望：0 failed
```

- [x] **Step 5: Defer commit**

---

### Task 5: 门 + 遗留清扫

**Files:**
- Modify: `openspec/changes/fix-spec-delta-modified-body-duplication/tasks.md`（勾选）

- [x] **Step 1: Run the local gates**

```bash
./test.sh --gates
./test.sh --full --regression      # 全绿或仅已登记的既有失败
openspec validate --all   # 0 failed（本仓的门；--strict 全仓本就红）
python3 -m pytest tests/unit/test_spec_delta_generator_modified.py -q
```

- [x] **Step 2: 语料快照**

```bash
python3 tests/fixtures/refresh_proposals_corpus_snapshot.py
python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q
```
（本 change 改了 improvement 正文 ⇒ 快照需要刷新；快照文件在 builder 写集内。）

- [x] **Step 3: 遗留清扫**

逐条核对并在 tasks.md 记录结论：
- 范围内是否有 TODO / 半截实现 / 注释掉的代码 / 临时调试日志 / 被 skip 的新增测试？
- 变异演练是否已 revert（`git status` 干净）？
- 是否有未登记的 deferral？有 ⇒ 补「另案（已登记：<slug>）」。

- [x] **Step 4: 勾选 tasks**

- [x] **Step 5: Defer commit**

所有变更在 archive 阶段统一提交。
