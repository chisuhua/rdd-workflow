# fix-deferral-registration-noise Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use skill_use("execute") to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `rddf doctor` 的 `deferral-registration` WARNING 从 **60 → 0**（其余 category 的 finding 不减少），做法是修三条实现偏差：① 终态/历史文档不再当活跃欠账（improvements 面复用既有状态分类器；`.rddf/reviews/**` 恒为历史留痕）② 登记形态放宽到「标记 or 指向真实存在的 improvement slug」③ 措辞被**引用**（引号 / 反引号 / 术语列举）不算 deferral；终态文档里的历史 deferral 落用户交付物普查清单 + doctor 一条 INFO 汇总，不静默丢弃。

**Architecture:** `_lib/deferral_registration.py` 内新增纯函数（`is_terminal_document` / `has_registration_target` / `has_bare_phrase` / `scan_terminal_findings`），终态词表**复用** `_lib/dashboard/improvement_status.py::classify_improvement_status`（**不新建、不复制**）；doctor check 只做消费（WARNING 只报活跃面 + 一条 INFO 汇总 + 既有 stale 豁免警告）。

**Tech Stack:** Python 3.11+ stdlib only。无新依赖。

**Boundary contract (ADR-0037 / add-deferral-registration-guard):**
- deferral **约定本身不变**（`DEFERRAL_PHRASES` / `REGISTERED_FORM` / `BACKLOG_FORM` / 必须带目标）；
- 终态词表**只**在 `_lib/dashboard/improvement_status.py` 一处（`test_phrase_list_has_one_definition_point` 同族守卫）；
- `scan_text(text, path="")` / `is_registered(line)` 的**签名与既有断言**不变（终端判定与 slug 存在性检查只在拿得到 `project_root` 的层生效）；
- 不自动为终态文档里的历史 deferral 创建 improvement（普查清单只是输入）；
- 不动治理面（`~/.config/opencode/**`）；不改其它 doctor category。

**Plan verification:**
- TDD：每个 Task 先写失败测试 → 跑（红）→ 实现 → 跑（绿）；
- 变异验证（AC-10）：① 终态判定改恒 `False` ⇒ AC-1 必红（回到 60）；② 去掉 slug 存在性检查 ⇒ AC-4 必红；③ 去掉「引用不算 deferral」判别 ⇒ AC-7 必红；命令与输出写入 `.rddf/reviews/fix-deferral-registration-noise-verify.md`；
- 收口：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；语料快照由**本批最后归档的 change** 统一刷新（若本 change 是最后一个则本 change 刷新）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/deferral_registration.py` | 新增 `_is_enclosed` / `has_bare_phrase`（引用不算）/ `_is_term_listing` / `has_registration_target(line, project_root=None)` / `is_terminal_document(path, project_root, statuses=None)` / `scan_terminal_findings(project_root, exemptions=None)`；`scan_project` 只看活跃面；`stale_exemptions` 走同一套有效扫描；`scan_text` / `is_registered` 保持兼容 |
| `skills/rdd-doctor/scripts/checks/deferral_registration_check.py` | WARNING 只报活跃面；终态文档的未登记 deferral ⇒ **一条 INFO**（`count=<N> census_path=<CENSUS_DOC>`）；`CENSUS_DOC = "docs/audit/deferral-registration-census-2026-12-24.md"` |
| `docs/audit/deferral-registration-census-2026-12-24.md` | **用户交付物**（落 `SCAN_DIRS` 之外 ⇒ 不被扫描）：逐条 `来源文档` / `行号` / `短语` / `文档终态判定` / `建议动作` |
| `.rddf/deferral-exemptions.txt` | 清理已失效条目（`stale_exemptions` 报告的那些；含规划批登记的 `fix-deferral-registration-noise.md`）——**只删不增** |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_deferral_registration_rules.py`（新） | AC-3/AC-4/AC-5/AC-6/AC-7/AC-9 的规则层单测（三形态登记 / 假 slug / 终态+reviews+fail-closed / 引用三形态 + 裸措辞仍报 / stale 与终态交互 / 签名兼容） |
| `tests/unit/test_deferral_registration.py` | 既有断言保持全绿（**不改**；只验证兼容） |
| `tests/unit/test_deferral_registration_check.py`（新） | doctor category 层：AC-2（活跃裸 deferral 必红）/ AC-1（本仓 0 WARNING，用隔离 fixture）/ AC-6（INFO 字段契约）/ stale 豁免警告 |

### Documentation / Verification

| File | Responsibility |
|---|---|
| `.rddf/reviews/fix-deferral-registration-noise-verify.md` | 验收报告：AC 逐条证据 + 变异验证 + 本仓实测（60 → 0） |

---

### Task 1: 引用不算 deferral（`has_bare_phrase`）

**Files:**
- Modify: `_lib/deferral_registration.py`（`_phrases_in` / `scan_text` 一带；约 `:71-99`）
- Test: `tests/unit/test_deferral_registration_rules.py`（新文件）

- [x] **Step 1: Write the failing test** — 新文件 `tests/unit/test_deferral_registration_rules.py`：

```python
"""Rule layer for fix-deferral-registration-noise (AC-3..AC-9).

Covers the three implementation fixes in ``_lib/deferral_registration.py``:
  - registration forms: marker forms + real backtick slug (fake slug still reported)
  - document terminality: improvements reuse classify_improvement_status;
    .rddf/reviews/** is always historical; missing/unparseable status fails closed
  - quoted mentions (「」 / "" / `code` / term listing) are NOT deferrals
"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from _lib.deferral_registration import (  # noqa: E402
    has_bare_phrase,
    has_registration_target,
    is_terminal_document,
    scan_project,
    scan_terminal_findings,
    scan_text,
    stale_exemptions,
)


def _project(tmp_path, files, exemptions=None):
    for rel, body in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    if exemptions is not None:
        exc = tmp_path / ".rddf" / "deferral-exemptions.txt"
        exc.parent.mkdir(parents=True, exist_ok=True)
        exc.write_text("".join(f"{e}\n" for e in exemptions), encoding="utf-8")
    return tmp_path


ACTIVE_IMP = "---\n优先级: P1\n状态: \"待审查\"\n---\n\n# x\n"


def test_quoted_mentions_are_not_deferrals(tmp_path):
    body = (
        "这里的「另案」只是引用。\n"            # 「」
        '讨论约定时写 "另案（已登记：fix-a）" 不构成欠账。\n'  # ""
        "代码形态 `另案` 也不算。\n"            # backtick
        "措辞清单：另案 / 另立 / 另行立项。\n"   # term listing (≥2 phrases)
    )
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE_IMP + body})
    assert scan_project(str(root)) == []


def test_bare_phrase_in_same_doc_is_still_reported(tmp_path):
    body = "这里的「另案」只是引用。\n这个缺陷裸写另案处理。\n"
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE_IMP + body})
    findings = scan_project(str(root))
    assert len(findings) == 1
    assert findings[0].line == 4  # ACTIVE_IMP 占 4 行（含尾部空行）


def test_has_bare_phrase_distinguishes_quote_from_use():
    assert has_bare_phrase("「另案」") is False
    assert has_bare_phrase("`另案`") is False
    assert has_bare_phrase("另案处理") is True
    assert has_bare_phrase("另案 / 另立") is False  # term listing
    # 后续另案 的「另案」inside a longer phrase is one term, not a listing
    assert has_bare_phrase("后续另案处理") is True


def test_scan_text_signature_and_behaviour_unchanged():
    assert len(scan_text("这里另案处理。\n", "x.md")) == 1
    assert len(scan_text("这里另案处理。\n")) == 1
    assert scan_text("状态: 已推迟（2026-11-20）\n", "x.md") == []
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_deferral_registration_rules.py -q` ⇒ 预期 `ImportError: cannot import name 'has_bare_phrase'` → 红。
- [x] **Step 3: Write minimal implementation** — `_lib/deferral_registration.py` 在 `_phrases_in` 之后新增：

```python
#: Quote / code wrappers: a phrase inside them is a MENTION, not a deferral.
_QUOTE_PAIRS: tuple[tuple[str, str], ...] = (
    ("「", "」"),
    ("“", "”"),
    ('"', '"'),
    ("`", "`"),
)


def _is_enclosed(line: str, start: int, end: int) -> bool:
    """True when ``line[start:end]`` sits inside a quote / code wrapper."""
    before, after = line[:start], line[end:]
    for open_ch, close_ch in _QUOTE_PAIRS:
        i = before.rfind(open_ch)
        if i < 0:
            continue
        if close_ch in before[i + 1:]:
            continue  # the nearest opener is already closed before the phrase
        j = after.find(close_ch)
        if j < 0:
            continue
        if open_ch in after[:j]:
            continue  # a new opener appears before the closer
        return True
    return False


def _is_term_listing(line: str) -> bool:
    """A line enumerating ≥2 distinct deferral wordings is a terminology list."""
    masked = line
    found: set[str] = set()
    for phrase in sorted(DEFERRAL_PHRASES, key=len, reverse=True):
        if phrase in masked:
            found.add(phrase)
            masked = masked.replace(phrase, "\x00")
    return len(found) >= 2


def _has_bare_occurrence(line: str, phrase: str) -> bool:
    start = 0
    while True:
        i = line.find(phrase, start)
        if i < 0:
            return False
        if not _is_enclosed(line, i, i + len(phrase)):
            return True
        start = i + len(phrase)


def has_bare_phrase(line: str) -> bool:
    """True when the line USES a deferral wording (not merely mentions it).

    A mention is: the wording inside 「」 / “” / "" / backtick code, or a line
    that enumerates several wordings (a terminology list). The same document
    may still contain a bare, unquoted wording — that one IS a deferral.
    """
    if _is_term_listing(line):
        return False
    return any(_has_bare_occurrence(line, phrase) for phrase in DEFERRAL_PHRASES)


def _bare_phrases_in(line: str) -> list[str]:
    if _is_term_listing(line):
        return []
    found = [p for p in DEFERRAL_PHRASES if _has_bare_occurrence(line, p)]
    return sorted(found, key=len, reverse=True)
```

  `scan_text` 改用 `_bare_phrases_in(line)`（`_phrases_in` 保留作内部原始词表查询）：

```python
def scan_text(text: str, path: str = "") -> list[DeferralFinding]:
    """Find unregistered, BARE deferrals in a document body."""
    findings: list[DeferralFinding] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        phrases = _bare_phrases_in(line)
        if not phrases:
            continue
        if is_registered(line):
            continue
        findings.append(...)  # 既有构造不变
    return findings
```

  `__all__` 追加 `"has_bare_phrase"`。
- [x] **Step 4: Run test to verify it passes** — 同一命令（-k 过滤前三个）⇒ PASS；`python3 -m pytest tests/unit/test_deferral_registration.py -q` ⇒ 既有断言全绿。
- [x] **Step 5: Defer commit**。

---

### Task 2: 登记形态三则 + 假 slug 不算（`has_registration_target`）

**Files:**
- Modify: `_lib/deferral_registration.py`（`is_registered` 之后）
- Test: `tests/unit/test_deferral_registration_rules.py`

- [x] **Step 1: Write the failing test** — 追加：

```python
def test_registration_forms_are_accepted(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/fix-carrier.md": ACTIVE_IMP,
        ".rddf/improvements/fix-a.md": ACTIVE_IMP
        + "A：另案（已登记：fix-b）处理。\n"
        + "B：另案（backlog：缓存层）处理。\n"
        + "C：这个缺陷已另案 `fix-carrier`。\n",
    })
    assert scan_project(str(root)) == []


def test_fake_slug_is_not_a_registration(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/fix-a.md": ACTIVE_IMP + "这个缺陷已另案 `not-a-real-slug`。\n",
    })
    findings = scan_project(str(root))
    assert len(findings) == 1, findings


def test_has_registration_target_without_project_root_only_accepts_markers():
    assert has_registration_target("另案（已登记：fix-b）") is True
    assert has_registration_target("另案（backlog：主题）") is True
    assert has_registration_target("已另案 `fix-b`") is False  # no root ⇒ no slug check
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_deferral_registration_rules.py -q -k "registration or fake_slug"` ⇒ 预期 `ImportError` / 断言红。
- [x] **Step 3: Write minimal implementation**：

```python
#: Inline backtick slug candidates (kebab-case; existence is checked below).
_BACKTICK_SLUG_RE = re.compile(r"`([a-z0-9][a-z0-9-]{2,})`")


def has_registration_target(line: str,
                            project_root: str | Path | None = None) -> bool:
    """True when the line carries a registration target.

    Accepted forms: 已登记：<slug> / backlog：<topic> markers, **or** (only
    when ``project_root`` is given) an inline backtick slug whose
    ``.rddf/improvements/<slug>.md`` really exists — a random backtick word
    is not a registration (the carrier must exist).
    """
    if is_registered(line):
        return True
    if project_root is None:
        return False
    root = Path(project_root)
    for match in _BACKTICK_SLUG_RE.finditer(line):
        slug = match.group(1)
        if (root / ".rddf" / "improvements" / f"{slug}.md").is_file():
            return True
    return False
```

  `scan_text` 内仍用 `is_registered(line)`（无 root）；`scan_project` 的扫描循环改用 `has_registration_target(line, root)`（见 Task 3 的 `_scan_lines`）。
- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ PASS。
- [x] **Step 5: Defer commit**。

---

### Task 3: 终态文档判定 + 活跃/终态分流 + stale 统一有效扫描

**Files:**
- Modify: `_lib/deferral_registration.py`（`scan_project` / `stale_exemptions` / 新增 `scan_terminal_findings`）
- Test: `tests/unit/test_deferral_registration_rules.py`

- [x] **Step 1: Write the failing test** — 追加：

```python
TERMINAL_SAMPLES = [
    "已拆分并全部交付（2026-12-01）",
    "✅ **已实施**（2026-12-18）",
    "✅ **已完成并归档**（2026-12-17 归档） · 原记录：待审查",
    "已合并到 fix-b",
    "已取代 by fix-b",
    "已拒绝（2026-12-01）",
    "已作废",
]


def test_terminal_samples_are_silent(tmp_path):
    files = {}
    for i, st in enumerate(TERMINAL_SAMPLES):
        files[f".rddf/improvements/t{i}.md"] = f"---\n状态: \"{st}\"\n---\n\n裸写另案处理。\n"
    root = _project(tmp_path, files)
    assert scan_project(str(root)) == []
    assert len(scan_terminal_findings(str(root))) == len(TERMINAL_SAMPLES)


def test_deferred_improvement_is_in_the_silent_set(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/d.md": "---\n状态: \"已推迟（2026-11-20）\"\n---\n\n裸写另案。\n"})
    assert is_terminal_document(".rddf/improvements/d.md", root) is True
    assert scan_project(str(root)) == []


def test_pending_and_approved_are_active(tmp_path):
    for st in ("待审查", "已批准（2026-12-24）"):
        root = _project(tmp_path, {".rddf/improvements/a.md": f"---\n状态: \"{st}\"\n---\n\n裸写另案。\n"})
        assert scan_project(str(root)) != []
        assert scan_terminal_findings(str(root)) == []


def test_missing_or_garbage_status_fails_closed(tmp_path):
    for body in ("# no front matter\n\n裸写另案。\n",
                 "---\n优先级: P1\n---\n\n裸写另案。\n",
                 "---\n状态: 完全未知的词\n---\n\n裸写另案。\n"):
        root = _project(tmp_path, {".rddf/improvements/x.md": body})
        assert scan_project(str(root)) != [], body  # conservative: reported


def test_reviews_surface_is_historical(tmp_path):
    root = _project(tmp_path, {
        ".rddf/reviews/some-review.md": "已知残留，另案。\n",
        ".rddf/improvements/fix-a.md": ACTIVE_IMP,
    })
    assert scan_project(str(root)) == []
    tf = scan_terminal_findings(str(root))
    assert [f.path for f in tf] == [".rddf/reviews/some-review.md"]


def test_stale_exemptions_use_the_effective_scan(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/term.md": "---\n状态: \"已完成并归档\"\n---\n\n裸写另案。\n",  # terminal
        ".rddf/improvements/act.md": ACTIVE_IMP + "裸写另案。\n",                     # active, unregistered
        ".rddf/improvements/reg.md": ACTIVE_IMP + "另案（已登记：fix-b）。\n",          # active, registered
    }, exemptions=[".rddf/improvements/term.md",
                   ".rddf/improvements/act.md",
                   ".rddf/improvements/reg.md"])
    stale = stale_exemptions(str(root))
    # terminal / registered ⇒ exemption no longer needed; active bare ⇒ still needed
    assert stale == [".rddf/improvements/term.md", ".rddf/improvements/reg.md"]
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_deferral_registration_rules.py -q` ⇒ 预期 `ImportError: scan_terminal_findings` / `is_terminal_document` → 红。
- [x] **Step 3: Write minimal implementation** — `_lib/deferral_registration.py`：

```python
def _status_map(project_root: str | Path) -> dict[str, str]:
    """name -> raw ``状态`` value for every improvement file (one dir read)."""
    from _lib.state_reader import read_improvement_entries

    try:
        entries = read_improvement_entries(str(project_root))
    except Exception:  # noqa: BLE001 — a diagnostic must not crash on bad state
        return {}
    return {
        e.get("name"): str(e.get("status") or "")
        for e in entries
        if isinstance(e, dict) and e.get("name")
    }


def _is_terminal_rel(rel: str, statuses: dict[str, str]) -> bool:
    """Terminal rule keyed on the relpath (see ``is_terminal_document``)."""
    from _lib.dashboard.improvement_status import classify_improvement_status

    rel = rel.replace(os.sep, "/")
    if rel.startswith(".rddf/reviews/"):
        return True  # historical review/verification audit trail
    if rel.startswith(".rddf/improvements/"):
        name = os.path.basename(rel)
        if name.endswith(".md"):
            name = name[:-3]
        is_terminal, label = classify_improvement_status(statuses.get(name, ""))
        return bool(is_terminal) or label == "已推迟"
    return False


def is_terminal_document(path: str | Path, project_root: str | Path,
                         statuses: dict[str, str] | None = None) -> bool:
    """True when a scanned document is a closed / historical record.

    - ``.rddf/reviews/**`` → always historical (activity is decided by the
      improvements surface only).
    - ``.rddf/improvements/*.md`` → reuse ``classify_improvement_status``
      (single terminal vocabulary); terminal **or** the explicit-deferral
      label ``已推迟`` is silent.
    - Missing / unparseable ``状态`` → False (fail-closed: still reported).
    """
    rel = os.path.relpath(str(path), str(project_root))
    if statuses is None:
        statuses = _status_map(project_root)
    return _is_terminal_rel(rel, statuses)


def _scan_lines(text: str, rel: str, project_root: str | Path | None) -> list[DeferralFinding]:
    """Effective scan for one document (bare phrases + registration target)."""
    findings: list[DeferralFinding] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        phrases = _bare_phrases_in(line)
        if not phrases:
            continue
        if has_registration_target(line, project_root):
            continue
        findings.append(DeferralFinding(path=rel, line=lineno,
                                        phrase=phrases[0],
                                        excerpt=line.strip()[:120]))
    return findings


def _partition_project(project_root: str | Path,
                       exemptions: list[str] | None = None):
    """Scan every non-exempted document; split active vs terminal."""
    root = Path(project_root)
    skip = set(exemptions if exemptions is not None else load_exemptions(root))
    statuses = _status_map(root)
    active: list[DeferralFinding] = []
    terminal: list[DeferralFinding] = []
    for path in iter_scan_targets(root):
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        if rel in skip:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        bucket = terminal if _is_terminal_rel(rel, statuses) else active
        bucket.extend(_scan_lines(text, rel, root))
    return active, terminal


def scan_project(project_root, exemptions=None) -> list[DeferralFinding]:
    """Unregistered deferrals in ACTIVE documents only."""
    active, _ = _partition_project(project_root, exemptions)
    return active


def scan_terminal_findings(project_root, exemptions=None) -> list[DeferralFinding]:
    """Unregistered deferrals inside terminal / historical documents
    (the census input — never silently dropped)."""
    _, terminal = _partition_project(project_root, exemptions)
    return terminal
```

  `stale_exemptions` 改用有效扫描：

```python
def stale_exemptions(project_root, exemptions=None) -> list[str]:
    root = Path(project_root)
    listed = exemptions if exemptions is not None else load_exemptions(root)
    statuses = _status_map(root)
    stale: list[str] = []
    for rel in listed:
        norm = rel.replace(os.sep, "/")
        if not (root / norm).is_file():
            stale.append(rel)
            continue
        try:
            text = (root / norm).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if _is_terminal_rel(norm, statuses):
            stale.append(rel)          # terminal docs never need an exemption now
            continue
        if not _scan_lines(text, norm, root):
            stale.append(rel)
    return stale
```

  `__all__` 追加 `"has_bare_phrase"`, `"has_registration_target"`, `"is_terminal_document"`, `"scan_terminal_findings"`。
- [x] **Step 4: Run test to verify it passes** — `python3 -m pytest tests/unit/test_deferral_registration_rules.py tests/unit/test_deferral_registration.py -q` ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 4: doctor check — WARNING 只报活跃面 + 终态 INFO 汇总

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/deferral_registration_check.py`
- Test: `tests/unit/test_deferral_registration_check.py`（新）

- [x] **Step 1: Write the failing test** — 新文件：

```python
"""rdd-doctor category `deferral-registration`: AC-1/AC-2/AC-6 at check level."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _run(project_root: str):
    checks_dir = PROJECT_ROOT / "skills" / "rdd-doctor" / "scripts"
    for extra in (str(checks_dir), str(PROJECT_ROOT)):
        if extra not in sys.path:
            sys.path.insert(0, extra)
    from checks.deferral_registration_check import run
    return run(project_root)


def _project(tmp_path, files, exemptions=None):
    for rel, body in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    if exemptions is not None:
        exc = tmp_path / ".rddf" / "deferral-exemptions.txt"
        exc.parent.mkdir(parents=True, exist_ok=True)
        exc.write_text("".join(f"{e}\n" for e in exemptions), encoding="utf-8")
    return tmp_path


ACTIVE = "---\n状态: \"待审查\"\n---\n\n# x\n"


def test_active_bare_deferral_is_a_warning(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE + "裸写另案。\n"})
    findings = [f for f in _run(str(root)) if f.severity.value == "WARNING"]
    assert len(findings) == 1
    assert findings[0].category == "deferral-registration"


def test_terminal_deferrals_become_one_info_summary(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/done.md": "---\n状态: \"已完成并归档\"\n---\n\n裸写另案。\n",
        ".rddf/reviews/r.md": "残留另案。\n",
        ".rddf/improvements/fix-a.md": ACTIVE,
    })
    findings = _run(str(root))
    warnings = [f for f in findings if f.severity.value == "WARNING"]
    infos = [f for f in findings if f.severity.value == "INFO"]
    assert warnings == []
    assert len(infos) == 1
    assert "count=2" in infos[0].snippet
    assert "docs/audit/deferral-registration-census-2026-12-24.md" in infos[0].fix_hint


def test_no_info_when_there_are_no_terminal_deferrals(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE})
    assert _run(str(root)) == []
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_deferral_registration_check.py -q` ⇒ 预期 INFO 断言红（当前无 INFO）。
- [x] **Step 3: Write minimal implementation** — `deferral_registration_check.py`：

```python
from doctor_render import Finding, Severity  # noqa: E402
from _lib.deferral_registration import (  # noqa: E402
    EXEMPTIONS_FILE,
    load_exemptions,
    scan_project,
    scan_terminal_findings,
    stale_exemptions,
)

_CATEGORY = "deferral-registration"
CENSUS_DOC = "docs/audit/deferral-registration-census-2026-12-24.md"


def run(project_root: str) -> list[Finding]:
    try:
        exemptions = load_exemptions(project_root)
        findings = []
        for item in scan_project(project_root, exemptions):  # active surface only
            findings.append(Finding(severity=Severity.WARNING, ...))  # 既有字段不变
        for rel in stale_exemptions(project_root, exemptions):
            findings.append(Finding(severity=Severity.WARNING, ...))   # 既有不变
        terminal_items = scan_terminal_findings(project_root, exemptions)
        if terminal_items:
            findings.append(
                Finding(
                    severity=Severity.INFO,
                    category=_CATEGORY,
                    file=CENSUS_DOC,
                    line=None,
                    snippet=f"count={len(terminal_items)} terminal/historical deferrals (census)",
                    fix_hint=f"历史欠账清单见 {CENSUS_DOC}（供 planner 决定是否补载体）",
                )
            )
        return findings
    except Exception as exc:  # noqa: BLE001 — unchanged
        ...
```

  同步更新模块 docstring（终态文档 ⇒ INFO + 普查）。
- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ 全绿；`tests/unit/test_deferral_registration.py -q` ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 5: 本仓降噪实测 + 普查文档 + 清理豁免清单

**Files:**
- Create: `docs/audit/deferral-registration-census-2026-12-24.md`
- Modify: `.rddf/deferral-exemptions.txt`（只删 stale 行）
- Test: `tests/unit/test_deferral_registration_check.py`

- [x] **Step 1: 生成普查文档** — 用一次性脚本从 `scan_terminal_findings("<repo>")` 产出（字段：`来源文档` / `行号` / `短语` / `文档终态判定` / `建议动作`；`文档终态判定` 取 `classify_improvement_status` 的 label 或 `reviews 面（历史审查留痕）`；`建议动作` = `补载体（立项 / 现有 improvement）或确认无需补`）；表头写明「用户交付物，供 planner 决定，不代写 improvement」。落 `docs/audit/` ⇒ 不在 `SCAN_DIRS`。
- [x] **Step 2: 加本仓守卫测试** — 在 `test_deferral_registration_check.py` 追加：

```python
def test_repo_has_zero_deferral_registration_warnings():
    from checks.deferral_registration_check import run
    findings = run(str(PROJECT_ROOT))
    warnings = [f for f in findings
                if f.category == "deferral-registration" and f.severity.value == "WARNING"]
    assert warnings == [], warnings[:5]


def test_census_doc_exists_and_is_complete():
    doc = PROJECT_ROOT / "docs/audit/deferral-registration-census-2026-12-24.md"
    assert doc.is_file()
    text = doc.read_text(encoding="utf-8")
    for header in ("来源文档", "行号", "短语", "文档终态判定", "建议动作"):
        assert header in text, header
    # census doc itself is outside SCAN_DIRS ⇒ 0 findings
    from _lib.deferral_registration import scan_project, scan_terminal_findings
    assert scan_project(str(PROJECT_ROOT)) == []
    n_terminal = len(scan_terminal_findings(str(PROJECT_ROOT)))
    rows = [ln for ln in text.splitlines() if ln.startswith("| ") and "`.rddf/" in ln]
    assert len(rows) == n_terminal, (len(rows), n_terminal)
```

- [x] **Step 3: 清理豁免清单** — `python3 -c "from _lib.deferral_registration import stale_exemptions; print('\n'.join(stale_exemptions('.')))"` 列出 stale 行 → 从 `.rddf/deferral-exemptions.txt` **只删**这些行（保留说明注释；不新增任何条目）。
- [x] **Step 4: 跑测试** — `python3 -m pytest tests/unit/test_deferral_registration_check.py tests/unit/test_deferral_registration_rules.py tests/unit/test_deferral_registration.py -q` ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 6: 变异验证（AC-10）+ 全量门

**Files:**
- Create: `.rddf/reviews/fix-deferral-registration-noise-verify.md`

- [x] **Step 1: 变异 ①终态判定恒 False** — 临时让 `_is_terminal_rel` 直接 `return False` ⇒ `python3 -m pytest tests/unit/test_deferral_registration_rules.py::test_terminal_samples_are_silent tests/unit/test_deferral_registration_check.py::test_repo_has_zero_deferral_registration_warnings -q` ⇒ 必红（并 `rddf doctor` WARNING 回到 ≈60）；复原。
- [x] **Step 2: 变异 ②去掉 slug 存在性检查** — 让 `has_registration_target` 对任何反引号 slug 都返回 True ⇒ `test_fake_slug_is_not_a_registration` 必红；复原。
- [x] **Step 3: 变异 ③去掉引用判别** — 让 `has_bare_phrase` 直接 `return any(p in line for p in DEFERRAL_PHRASES)`（或 `_bare_phrases_in` 回退 `_phrases_in`）⇒ `test_quoted_mentions_are_not_deferrals` 必红；复原。
- [x] **Step 4: 全量门** — `python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；记录变异命令/输出到 `.rddf/reviews/fix-deferral-registration-noise-verify.md`。
- [x] **Step 5: Defer commit** — P2 完成后在 worktree 内聚合 commit。

---

## 自检（self-review）

- **Spec 覆盖**：AC-1（Task 5）/ AC-2（Task 4）/ AC-3（Task 2）/ AC-4（Task 2）/ AC-5（Task 3）/ AC-6（Task 4+5）/ AC-7（Task 1）/ AC-8（Task 5 只删不增）/ AC-9（Task 3+既有测试）/ AC-10（Task 6）/ AC-11（Task 6）。
- **占位符扫描**：无 TBD；普查文档生成步骤给出字段与来源（一次性脚本，不落库）。
- **类型一致**：`has_registration_target(line, project_root=None)` / `is_terminal_document(path, project_root, statuses=None)` / `scan_terminal_findings(project_root, exemptions=None)` 在 4 个测试文件中签名一致。
- **已知口径说明**：AC-9 原文「`stale_exemptions` 在终态文件上不再恒判『可清理』」与 What-Changes 项 5「`stale_exemptions` 改用与 `scan_project` 同一套有效扫描」方向相反 —— 本计划按**操作条款**（改用同一套有效扫描 + AC-8「已失效条目清理后 AC-1 仍成立」）实现：终态文档不再需要豁免 ⇒ 实例上会判为 stale（可清理）。该偏差在验收报告记录。
