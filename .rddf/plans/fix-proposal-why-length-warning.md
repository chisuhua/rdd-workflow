# fix-proposal-why-length-warning Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 P0 生成的 proposal 的 `## Why`（trim 后，JS UTF-16 口径）恒 ≤ 1000 字符，并在被收敛时保留指向源 improvement 的指针行，从根上消除 `openspec archive` 的「Why section should not exceed 1000 characters」告警。

**Architecture:** 在 `skills/rdd-builder/scripts/generate_full_proposal.py` 内新增 4 个纯函数（`_js_len` / `_open_fence` / `_hard_cut` / `_converge_why`），由 `generate_full_proposal()` 在写模板前对**合并后的** Why 调用一次；`generate_full_proposal()` 增加可选第三参 `improvement_name`（旧两参调用兼容），`__main__` 把已有的 `SOURCE_IMPROVEMENT`（回退 basename）提前算出并传入。截断按「段落 → 行 → 句末标点 → 硬截」降级链选切点，每个切点必须「围栏闭合 + 不切表格行」才可用。

**Tech Stack:** Python 3（stdlib only）、pytest、`./test.sh`（ruff + mypy strict + pytest + bats）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-builder/scripts/generate_full_proposal.py` | 新增 UTF-16 计数、围栏检测、硬截、Why 收敛 4 个函数；`generate_full_proposal()` 增可选参 `improvement_name` 并在模板前调用收敛；`__main__` 提前算 `source` 并传入 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_generate_full_proposal_why_length.py` | 新建：AC-1 / AC-2 / AC-3 / AC-5 的全部边界用例 + 全语料不变量（AC-4） + 版本锚定提示（AC-6） |
| `tests/unit/test_generate_full_proposal_corpus.py` | 改：生成调用补 `improvement_name=path.stem`，使快照指纹与 P0 真实产出一致 |
| `tests/fixtures/refresh_proposals_corpus_snapshot.py` | 改：刷新脚本同样补 `improvement_name=path.stem` |
| `tests/fixtures/proposals_corpus_snapshot.json` | 改：同 commit 刷新（仅原超限条目 sha 变化） |

---

### Task 1: UTF-16 计数口径 + 短 Why 不回归

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py:334-445`（`generate_full_proposal`）
- Test: `tests/unit/test_generate_full_proposal_why_length.py`

- [x] **Step 1: Write the failing test**

新建 `tests/unit/test_generate_full_proposal_why_length.py`：

```python
"""proposal `## Why` 长度收敛守卫（AC-1 / AC-2 / AC-3 / AC-5）。

为什么用 JS UTF-16 口径：上游 openspec 的 `MAX_WHY_SECTION_LENGTH = 1000` 是 zod `.max()`，
数的是 JS 字符串长度（UTF-16 code units）；Python `len()` 数 code point ⇒ emoji 会少算。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "skills" / "rdd-builder" / "scripts"))

_SCRIPT = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
_spec = importlib.util.spec_from_file_location("gen_fp_why_len", _SCRIPT)
gen_fp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen_fp)

_js_len = gen_fp._js_len
MAX_WHY_CHARS = gen_fp.MAX_WHY_CHARS


def _why_of(proposal: str) -> str:
    """取 proposal 的 `## Why` 正文（到下一个 `#`/`##` 为止，trim 后）—— 与上游同口径。"""
    rest = proposal.split("## Why", 1)[1]
    for stop in ("\n# ", "\n## "):
        idx = rest.find(stop)
        if idx != -1:
            rest = rest[:idx]
    return rest.strip()


def test_js_len_counts_utf16_code_units() -> None:
    """ASCII 1 unit；BMP 中文 1 unit；emoji（代理对）2 units。"""
    assert _js_len("abc") == 3
    assert _js_len("中文") == 2
    assert _js_len("♻️") == 2  # U+267B + U+FE0F，均在 BMP ⇒ 2 units
    assert _js_len("😀") == 2  # 增补平面 ⇒ 代理对 2 units


def test_short_why_is_byte_identical() -> None:
    """短 Why ⇒ 输出逐字不变（不追加指针行、不加省略号）。"""
    md = "# fix-short\n\n## Why\n\nThe user wants a short reason.\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-short", md)
    assert "The user wants a short reason." in out
    assert "完整 Why 见" not in out
    assert "…" not in out


def test_why_exactly_at_limit_is_not_truncated() -> None:
    """=1000 边界（UTF-16 口径）⇒ 不收敛（AC-2）。"""
    body = "A" * MAX_WHY_CHARS
    md = f"# fix-edge\n\n## Why\n\n{body}\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-edge", md, improvement_name="fix-edge")
    assert _js_len(_why_of(out)) == MAX_WHY_CHARS
    assert "完整 Why 见" not in out
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: FAIL — `AttributeError: module 'gen_fp_why_len' has no attribute '_js_len'`（`generate_full_proposal` 也不接受 `improvement_name` ⇒ TypeError）

- [x] **Step 3: Write minimal implementation**

在 `skills/rdd-builder/scripts/generate_full_proposal.py` 的 `generate_full_proposal` **之前**插入：

```python
#: 上游 openspec 的 Why 长度上限（**硬编码，无配置项**）：
#: `@fission-ai/openspec` v1.14.3 `dist/core/validation/constants.js:8`
#: ⇒ `MAX_WHY_SECTION_LENGTH = 1000`；判定点 `dist/core/schemas/change.schema.js:20`（zod `.max()`）。
#: 计数口径 = JS UTF-16 code units（见 `_js_len`）。上游升级 ⇒ 该值可能变；
#: `tests/unit/test_generate_full_proposal_why_length.py::test_upstream_constant_anchor` 会 xfail 提示。
MAX_WHY_CHARS = 1000


def _js_len(s: str) -> int:
    """JS 字符串长度（UTF-16 code units）—— 与 zod `.max(1000)` 同口径。

    Python 的 `len()` 数 code point ⇒ emoji / 增补平面会少算 2× ⇒ 不能用。
    """
    return len(s.encode("utf-16-le")) // 2
```

并把函数签名改成：

```python
def generate_full_proposal(
    change_name: str, improvements_md: str, improvement_name: str | None = None
) -> str:
```

（本步**只**改签名 + 加常量/计数函数；收敛逻辑在 Task 2 接入。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: PASS（3 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: 超长收敛 + 指针行（AC-1 主体 / AC-5）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py:334-445`
- Test: `tests/unit/test_generate_full_proposal_why_length.py`

- [x] **Step 1: Write the failing test**

追加到 `tests/unit/test_generate_full_proposal_why_length.py`：

```python
LONG_PARAGRAPH = "超长理由。" * 300  # 1500 chars ⇒ 必然超限


def test_overlong_why_is_converged_with_pointer() -> None:
    """超长 Why ⇒ 收敛到 ≤1000（UTF-16）+ 指针行 + 省略号（AC-1）。"""
    md = f"# fix-long\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-long", md, improvement_name="fix-long")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert "完整 Why 见 `.rddf/improvements/fix-long.md`" in why
    assert "…" in why


def test_overlong_why_sensitivity_is_explicit() -> None:
    """守卫敏感度（AC-5）：原始合并 Why > 1000 且结果 ≤ 1000 且含指针。"""
    md = f"# fix-long\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n"
    raw = LONG_PARAGRAPH
    assert _js_len(raw) > MAX_WHY_CHARS
    out = gen_fp.generate_full_proposal("fix-long", md, improvement_name="fix-long")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert ".rddf/improvements/fix-long.md" in why


def test_pointer_uses_improvement_name_not_change_name() -> None:
    """派生 change（change 名 ≠ improvement 名）⇒ 指针仍指 improvement（AC-1）。"""
    md = f"# fix-derived\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-derived", md, improvement_name="src-improvement")
    why = _why_of(out)
    assert ".rddf/improvements/src-improvement.md" in why
    assert ".rddf/improvements/fix-derived.md" not in why


def test_no_improvement_name_keeps_original_text() -> None:
    """无 improvement 名 ⇒ 不截断（不静默丢信息）+ stderr 诊断。"""
    md = f"# fix-noname\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-noname", md)
    assert LONG_PARAGRAPH.strip() in _why_of(out)
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: FAIL — 收敛未实现 ⇒ `assert _js_len(why) <= 1000` 失败

- [x] **Step 3: Write minimal implementation**

在 `generate_full_proposal` 之前追加：

```python
def _why_pointer(improvement_name: str) -> str:
    """指向源 improvement 的指针行（信息兜底：完整 Why 留在 improvement）。"""
    return f"> 完整 Why 见 `.rddf/improvements/{improvement_name}.md`"


def _cut_tiers(body: str, limit: int) -> list[list[int]]:
    """降级链候选切点：段落 → 行 → 句末标点；每档内按位置倒序（最靠后优先）。"""
    window = body[: limit + 1]
    para = sorted({m.start() for m in re.finditer(r"\n\n", window)}, reverse=True)
    lines = sorted({m.start() for m in re.finditer(r"\n", window)}, reverse=True)
    sent = sorted({m.end() for m in re.finditer(r"[。！？.!?](?=\s|$)", window)}, reverse=True)
    return [para, lines, sent]


def _converge_why(why: str, improvement_name: str | None) -> str:
    """把 Why 正文收敛到 ≤ MAX_WHY_CHARS（UTF-16 口径），超长时追加指针行。

    短 Why 原样返回（逐字不变）。无 improvement 名 ⇒ 不收敛（不静默丢信息）。
    """
    body = why.strip()
    if _js_len(body) <= MAX_WHY_CHARS:
        return body
    if not improvement_name:
        print(
            "⚠️  proposal: 未提供 improvement 名 ⇒ 跳过 Why 长度收敛",
            file=sys.stderr,
        )
        return body
    pointer = _why_pointer(improvement_name)
    budget = MAX_WHY_CHARS - _js_len(pointer) - 2  # 2 = 指针前的 "\n\n"
    limit = budget - _js_len("…")
    for tier in _cut_tiers(body, limit):
        for cut in tier:
            if cut <= 0 or cut > limit:
                continue
            head = body[:cut].rstrip()
            cand = f"{head}…"
            if _js_len(cand) <= budget:
                return f"{cand}\n\n{pointer}"
    # 段落 / 行 / 句末都不可用 ⇒ 硬截（Task 3 补围栏与表格安全）
    hard = body[:limit].rstrip()
    return f"{hard}…\n\n{pointer}"
```

并把 `generate_full_proposal` 里写模板的那一段（`why` 变量算完之后、return 之前）改成：

```python
    why = _converge_why(why, improvement_name)
```

（放在 `acceptance` / `in_scope_items` 等计算之后、`return (` 之前即可。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: PASS（7 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: 围栏 / 表格安全 + 硬截（AC-1 边界）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py`
- Test: `tests/unit/test_generate_full_proposal_why_length.py`

- [x] **Step 1: Write the failing test**

追加到测试文件：

```python
FENCE_BODY = (
    "第一段说明。\n\n"
    "```python\n"
    "print('很长的一行代码 " + "x" * 900 + "')\n"
    "```\n\n"
    "收尾说明。"
)


def test_cut_never_leaves_unclosed_fence() -> None:
    """切点落在围栏内 ⇒ 回退到安全边界；产出不得有未闭合 fence（AC-1）。"""
    md = f"# fix-fence\n\n## Why\n\n{FENCE_BODY}\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-fence", md, improvement_name="fix-fence")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert gen_fp._open_fence(why) is None


def test_cut_never_splits_a_table_row() -> None:
    """表格行不得被切开（切点必须落在行边界）。"""
    table = "| 列 A | 列 B |\n| --- | --- |\n" + "".join(
        f"| 行 {i} | {'值' * 60} |\n" for i in range(12)
    )
    md = f"# fix-table\n\n## Why\n\n{table}\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-table", md, improvement_name="fix-table")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    for line in why.split("\n"):
        if line.lstrip().startswith("|"):
            assert line.rstrip().endswith("|"), f"表格行被切开：{line!r}"


def test_single_huge_paragraph_is_hard_cut() -> None:
    """首段 >1000（段落/行/句末都不可用）⇒ 硬截且仍 ≤1000 + 指针。"""
    huge = "字" * 3000
    md = f"# fix-huge\n\n## Why\n\n{huge}\n\n## 范围\n\n- A\n"
    out = gen_fp.generate_full_proposal("fix-huge", md, improvement_name="fix-huge")
    why = _why_of(out)
    assert _js_len(why) <= MAX_WHY_CHARS
    assert ".rddf/improvements/fix-huge.md" in why
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: FAIL — `AttributeError: module 'gen_fp_why_len' has no attribute '_open_fence'`

- [x] **Step 3: Write minimal implementation**

在 `generate_full_proposal` 之前追加：

```python
def _open_fence(text: str) -> str | None:
    """未闭合的围栏标记（``` / ~~~）；全部闭合 ⇒ None。

    栈语义：同种围栏标记成对；不同标记各自计一次（保守：宁可判为未闭合）。
    """
    stack: list[str] = []
    for line in text.split("\n"):
        m = re.match(r"^\s*(`{3,}|~{3,})", line)
        if not m:
            continue
        marker = m.group(1)
        if stack and stack[-1][0] == marker[0]:
            stack.pop()
        else:
            stack.append((marker[0], marker))
    return stack[-1][1] if stack else None


def _in_table_row(text: str, pos: int) -> bool:
    """切点是否落在表格行内部（表格行 = 行首 `|`）。"""
    line_start = text.rfind("\n", 0, pos) + 1
    return text[line_start:pos].lstrip().startswith("|")


def _hard_cut(body: str, limit: int) -> str:
    """按 UTF-16 边界硬截到 ≤ limit units（不劈开代理对）；尽量落在行边界。"""
    out: list[str] = []
    used = 0
    for ch in body:
        width = 2 if ord(ch) > 0xFFFF else 1
        if used + width > limit:
            break
        out.append(ch)
        used += width
    text = "".join(out).rstrip()
    nl = text.rfind("\n")
    if nl > 0:
        text = text[:nl].rstrip()
    return text
```

并把 `_converge_why` 的候选循环与硬截分支替换为：

```python
    for tier in _cut_tiers(body, limit):
        for cut in tier:
            if cut <= 0 or cut > limit:
                continue
            if _in_table_row(body, cut):
                continue
            head = body[:cut].rstrip()
            if _open_fence(head) is not None:
                continue
            cand = f"{head}…"
            if _js_len(cand) <= budget:
                return f"{cand}\n\n{pointer}"
    # 硬截：按 UTF-16 边界切，回退到行边界，必要时闭合围栏
    hard = _hard_cut(body, limit)
    marker = _open_fence(hard)
    if marker:
        hard = f"{hard}\n{marker}"
    cand = f"{hard}…"
    if _js_len(cand) > budget:  # 闭合围栏吃掉了预算 ⇒ 再切一次
        hard = _hard_cut(body, max(limit - (_js_len(cand) - budget), 0))
        marker = _open_fence(hard)
        if marker:
            hard = f"{hard}\n{marker}"
        cand = f"{hard}…"
    return f"{cand}\n\n{pointer}"
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: PASS（10 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: CLI 传参 —— `SOURCE_IMPROVEMENT` 优先、回退 basename（AC-1 派生项）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py:690-760`（`__main__`）
- Test: `tests/unit/test_generate_full_proposal_why_length.py`

- [x] **Step 1: Write the failing test**

追加到测试文件：

```python
def test_cli_passes_source_improvement_to_pointer(tmp_path) -> None:
    """CLI：SOURCE_IMPROVEMENT 优先于文件名 basename（派生 change 场景）。"""
    import os
    import subprocess

    script = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
    imp = tmp_path / "other-name.md"
    imp.write_text(f"# fix-x\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n", encoding="utf-8")
    env = dict(os.environ)
    env.update({
        "IMPROVEMENTS_PATH": str(imp),
        "CHANGE_NAME": "fix-x",
        "SOURCE_IMPROVEMENT": "src-improvement",
    })
    res = subprocess.run(
        ["python3", str(script)], capture_output=True, text=True, env=env, timeout=60,
    )
    assert res.returncode == 0, res.stderr
    assert ".rddf/improvements/src-improvement.md" in res.stdout


def test_cli_falls_back_to_improvement_basename(tmp_path) -> None:
    """CLI：未给 SOURCE_IMPROVEMENT ⇒ 回退 improvements 文件 basename。"""
    import os
    import subprocess

    script = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
    imp = tmp_path / "my-improvement.md"
    imp.write_text(f"# fix-y\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n", encoding="utf-8")
    env = dict(os.environ)
    env.update({"IMPROVEMENTS_PATH": str(imp), "CHANGE_NAME": "fix-y"})
    env.pop("SOURCE_IMPROVEMENT", None)
    res = subprocess.run(
        ["python3", str(script)], capture_output=True, text=True, env=env, timeout=60,
    )
    assert res.returncode == 0, res.stderr
    assert ".rddf/improvements/my-improvement.md" in res.stdout
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: FAIL — CLI 路径未把 improvement 名传给生成器 ⇒ 指针缺失（Task 2 的实现里 `__main__` 仍用旧的 2 参调用）

- [x] **Step 3: Write minimal implementation**

在 `skills/rdd-builder/scripts/generate_full_proposal.py` 的 `__main__` 块里，把 `source` 的计算**上移**到
`generate_full_proposal(...)` 调用之前，并把 improvement 名传进去：

```python
    else:
        source = os.environ.get("SOURCE_IMPROVEMENT", "").strip()
        if not source:
            source = os.path.splitext(os.path.basename(improvements_path))[0]
        body = generate_full_proposal(change_name, text, improvement_name=source)
        # ADR-0065 Decision 5: 派生 change 的 AC 归属必须是**机读**字段 …
        if "**ac_sharing**:" not in body:
            ...
```

（删掉原来位于 `body = ...` 之后的 `source = os.environ.get("SOURCE_IMPROVEMENT", "").strip()` 两行，
其余 ac_sharing / siblings 逻辑**逐字不动**。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: PASS（12 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: 其它段不动 + delta 不读 Why（AC-3 / AC-6 证据）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py`
- Test: `tests/unit/test_generate_full_proposal_why_length.py`

- [x] **Step 1: Write the failing test**

追加到测试文件：

```python
def test_other_sections_are_byte_identical() -> None:
    """超长收敛不得改动 `## Why` 之外的任何段（AC-3）。"""
    base = (
        "# fix-sec\n\n## Why\n\n{LONG}\n\n## 范围\n\n"
        "**In Scope**:\n\n- 改 A\n\n**Out of Scope**:\n\n- 不做 B\n\n"
        "## Capabilities\n\n- MUST：X\n\n## Impact\n\n- 影响 Y\n\n"
        "## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar\n"
    ).format(LONG=LONG_PARAGRAPH)
    out = gen_fp.generate_full_proposal("fix-sec", base, improvement_name="fix-sec")
    assert "**In Scope**:\n\n- 改 A" in out
    assert "**Out of Scope**:\n\n- 不做 B" in out
    assert "## Capabilities\n\n- MUST：X" in out
    assert "## Impact\n\n- 影响 Y" in out
    assert "## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar" in out


def test_acceptance_is_byte_identical_to_source() -> None:
    """`## Acceptance` 与源 improvement 逐字节一致（ADR-0065 AC-2）。"""
    md = f"# fix-acc\n\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n\n## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar\n"
    out = gen_fp.generate_full_proposal("fix-acc", md, improvement_name="fix-acc")
    assert "## Acceptance\n\n- [ ] AC-1：foo\n- [ ] AC-2：bar" in out


def test_generate_spec_delta_does_not_read_why() -> None:
    """`generate_spec_delta` 不读 Why 正文（改 Why 长度 ⇒ delta 不变）。"""
    carrier = "**delta**: added why-length-guard\n**语义要求**: req-a | body-a | scen-a | when-a | then-a\n"
    short = f"# fix-d\n\n{carrier}\n## Why\n\n短。\n\n## 范围\n\n- A\n"
    long = f"# fix-d\n\n{carrier}\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n"
    assert gen_fp.generate_spec_delta(short, "fix-d") == gen_fp.generate_spec_delta(long, "fix-d")
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: FAIL（`generate_spec_delta` 对未声明 delta 抛 `DeltaNotRequested` ⇒ 用例写法需在实现里补一个
真正声明了 delta 的载体；见 Step 3 的说明。）

- [x] **Step 3: Write minimal implementation**

`generate_spec_delta` 本身**不需要改**：它只解析 `**delta**` / `**语义要求**` 载体。Step 1 的第三条用例
改用**真实可用**的载体（`generate_spec_delta` 要求 delta 已声明且场景名齐全），断言：

```python
def test_generate_spec_delta_does_not_read_why() -> None:
    carrier = (
        "**delta**: added why-length-guard\n"
        "**语义要求**: req-a | body-a | scen-a | when-a | then-a\n"
    )
    short = f"# fix-d\n\n{carrier}\n## Why\n\n短。\n\n## 范围\n\n- A\n"
    long = f"# fix-d\n\n{carrier}\n## Why\n\n{LONG_PARAGRAPH}\n\n## 范围\n\n- A\n"
    a = gen_fp.generate_spec_delta(short, "fix-d")
    b = gen_fp.generate_spec_delta(long, "fix-d")
    assert a == b
```

若 `generate_spec_delta` 因「MODIFIED 须含既有 Scenario」等前置条件抛异常，则把用例改为
**等价证据**：同一 carrier 下，仅改变 `## Why` 长度，生成结果字节一致（用 `pytest.raises` 包裹并比较
异常类型与消息不含 Why 内容）。**不允许**把该用例改成「跳过断言」。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py -v`
Expected: PASS（15 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: 全语料不变量 + 快照刷新 + 上游版本锚定（AC-4 / AC-6）

**Files:**
- Modify: `tests/fixtures/refresh_proposals_corpus_snapshot.py:86-101`
- Modify: `tests/unit/test_generate_full_proposal_corpus.py:71-86`
- Modify: `tests/fixtures/proposals_corpus_snapshot.json`
- Test: `tests/unit/test_generate_full_proposal_why_length.py`

- [x] **Step 1: Write the failing test**

追加到测试文件：

```python
def test_every_tracked_improvement_why_is_within_limit() -> None:
    """全语料不变量（AC-4）：每份 tracked improvement 生成的 Why ≤ 1000。

    **不依赖快照** ⇒ 即使有人「刷新快照把 bug 烘进去」，本用例仍然红。
    """
    import importlib.util as _ilu

    refresh = _ROOT / "tests" / "fixtures" / "refresh_proposals_corpus_snapshot.py"
    rspec = _ilu.spec_from_file_location("corpus_refresh_why", refresh)
    corpus = _ilu.module_from_spec(rspec)
    rspec.loader.exec_module(corpus)

    offenders = []
    for path in corpus.tracked_improvements():
        md = path.read_text(encoding="utf-8")
        out = gen_fp.generate_full_proposal(path.stem, md, improvement_name=path.stem)
        length = _js_len(_why_of(out))
        if length > MAX_WHY_CHARS:
            offenders.append((path.stem, length))
    assert not offenders, f"以下 improvement 的 Why 仍超限：{offenders}"


def test_upstream_constant_anchor() -> None:
    """上游常量锚定：openspec ≠ 1.14.3 时 xfail 提示复核（AC-6 的漂移可见性）。"""
    import pytest

    sys.path.insert(0, str(_ROOT))
    from _lib.openspec_version import current_version

    version = current_version()
    if version is None or version != (1, 14, 3):
        pytest.xfail(
            "openspec 版本不是 1.14.3 ⇒ 复核上游 MAX_WHY_SECTION_LENGTH "
            "(dist/core/validation/constants.js:8) 是否仍为 1000"
        )
    assert gen_fp.MAX_WHY_CHARS == 1000
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py::test_every_tracked_improvement_why_is_within_limit -v`
Expected: FAIL — 仍有 improvement 的 Why 超限（收敛尚未接入生成路径 / 快照未刷新时 corpus 调用未传名）

- [x] **Step 3: Write minimal implementation**

1. `tests/fixtures/refresh_proposals_corpus_snapshot.py:88` 改为：

```python
        out = gen_fp.generate_full_proposal(path.stem, md, improvement_name=path.stem)
```

2. `tests/unit/test_generate_full_proposal_corpus.py:76` 改为：

```python
        out = gen_fp.generate_full_proposal(path.stem, md, improvement_name=path.stem)
```

（两侧必须一致，否则快照指纹与测试重算的指纹不一致 ⇒ 快照用例红。）

3. 刷新快照：

Run: `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`
Expected: `snapshot refreshed: N improvements → .../proposals_corpus_snapshot.json`

4. 核对「diff 仅原超限条目受影响」：

Run: `git diff --stat tests/fixtures/proposals_corpus_snapshot.json`
Expected: 只有 sha256 行变化，且变化条目数 == 原本超限的 improvement 条数
（原本超限条目可用 `git stash`-free 方式核对：改动前先记录基线清单，或直接用本 step 的不变量用例
逐份比对 `_js_len(原始合并 Why) > 1000` 的条目集合与 `git diff` 的条目集合一致）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_why_length.py tests/unit/test_generate_full_proposal_corpus.py tests/unit/test_generate_full_proposal.py -v`
Expected: PASS（全部 passed，无 xfail 以外的跳过）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 7: 全量回归 + 门禁（AC-6）

**Files:**
- Test: `tests/unit/`
- Test: `tests/integration/`
- Test: `./test.sh`

- [x] **Step 1: 跑 unit 全量**

Run: `python3 -m pytest tests/unit/ -q`
Expected: 全部 passed

- [x] **Step 2: 跑本地门**

Run: `./test.sh --gates`
Expected: ALL PASSED（ruff + mypy strict + doctor structural + 断言质量/隔离门）

- [x] **Step 3: 跑快速回归**

Run: `./test.sh --quick`
Expected: 全绿（pytest unit + smoke + 门）

- [x] **Step 4: 跑 bats 回归（若时间允许，归档前必跑）**

Run: `./test.sh --bats`
Expected: 无新增失败（已知失败看 `tests/KNOWN_FAILURES.txt` 基线）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；归档阶段统一提交。
