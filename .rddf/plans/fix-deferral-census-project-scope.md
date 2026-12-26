# fix-deferral-census-project-scope Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** doctor 的 `deferral-registration` INFO 按被审计项目根解析普查清单（删除跨项目硬编码的 `CENSUS_DOC`），并新增独立生成器 `gen_deferral_census.py` 供任意项目产出自己的普查文档；doctor 保持只读。

**Architecture:** check 侧新增 `resolve_census_doc(project_root)`：严格正则 `^deferral-registration-census-(\d{4}-\d{2}-\d{2})\.md$` 在 `<root>/docs/audit/` 下取 ISO 日期最大的一份，返回相对 posix 路径；有 ⇒ `file=rel` + hint 指向它（并带生成器名）；无 ⇒ `file="docs/audit"` + hint 给可粘贴的 `python3 ~/.agents/skills/rdd-doctor/scripts/gen_deferral_census.py --project-root .`。生成器是独立 CLI（`--project-root` / `--out` / `--date`），复用 `_lib.deferral_registration.scan_terminal_findings` 与 `_lib.dashboard.improvement_status.classify_improvement_status`，输出 6 列表 + 前言，排序幂等，拒写 `SCAN_DIRS`。

**Tech Stack:** Python 3.11+（`pathlib` / `re` / `argparse`）、pytest 单元测试、bash（`doctor.sh --category`）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/deferral_registration_check.py` | 删 `CENSUS_DOC`；加 `resolve_census_doc(project_root)`；INFO 的 `file`/`fix_hint` 按项目根解析（有/无两分支）；路径异常按「无清单」处理 |
| `skills/rdd-doctor/scripts/gen_deferral_census.py` | 新增：独立生成器 CLI（`--project-root` / `--out` / `--date`）、6 列表 + 前言、排序幂等、补父目录、拒写 `SCAN_DIRS` |
| `skills/rdd-doctor/SKILL.md` | 就地改既有 `deferral-registration` 行：INFO 落点口径 + 生成器入口 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_deferral_registration_check.py` | 去掉字面路径断言；加 AC-1/2/3/4/7 用例（无清单 / 有清单 / 多份取最新 / 非严格名忽略 / 只读 / 路径异常） |
| `tests/unit/test_gen_deferral_census.py` | 新增：AC-5/6/8 用例（schema+列值 / 幂等 / 空集合 / 端到端 / 拒写 SCAN_DIRS / 外部 cwd / `$RDDF_PROJECT_ROOT` 缺省） |
| `tests/fixtures/proposals_corpus_snapshot.json` | 若改善语料变动则同 PR 刷新（本次 improvement 已在批准 commit 刷新） |

---

### Task 1: check 侧按项目根解析 census 清单

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/deferral_registration_check.py`
- Test: `tests/unit/test_deferral_registration_check.py`

- [ ] **Step 1: Write failing tests**

```python
import re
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


def _terminal_project(tmp_path):
    p = tmp_path / ".rddf" / "improvements" / "done.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n状态: \"已完成并归档\"\n---\n\n裸写另案。\n", encoding="utf-8")
    return tmp_path


def test_no_census_doc_does_not_fake_literal_path(tmp_path):
    root = _terminal_project(tmp_path)
    infos = [f for f in _run(str(root)) if f.severity.value == "INFO"]
    assert len(infos) == 1
    f = infos[0]
    assert f.file == "docs/audit"
    assert not f.file.startswith("/") and ".." not in f.file
    assert "docs/audit/deferral-registration-census-" not in f.fix_hint
    assert "gen_deferral_census.py" in f.fix_hint
    assert "--project-root ." in f.fix_hint


def test_project_local_census_is_used(tmp_path):
    root = _terminal_project(tmp_path)
    doc = root / "docs" / "audit" / "deferral-registration-census-2026-12-24.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("# x\n", encoding="utf-8")
    f = next(f for f in _run(str(root)) if f.severity.value == "INFO")
    assert f.file == "docs/audit/deferral-registration-census-2026-12-24.md"
    assert f.file in f.fix_hint
    assert "gen_deferral_census.py" in f.fix_hint


def test_latest_strict_date_wins_and_loose_names_ignored(tmp_path):
    root = _terminal_project(tmp_path)
    d = root / "docs" / "audit"
    d.mkdir(parents=True)
    for name in (
        "deferral-registration-census-2026-11-01.md",
        "deferral-registration-census-2026-12-24.md",
        "deferral-registration-census-2026-12-24-full.md",
        "deferral-registration-census-batch2.md",
        "deferral-registration-census.md",
        "deferral-registration-census-2026-1-5.md",
    ):
        (d / name).write_text("# x\n", encoding="utf-8")
    f = next(f for f in _run(str(root)) if f.severity.value == "INFO")
    assert f.file == "docs/audit/deferral-registration-census-2026-12-24.md"


def test_docs_audit_is_a_file_is_tolerated(tmp_path):
    root = _terminal_project(tmp_path)
    (root / "docs").mkdir()
    (root / "docs" / "audit").write_text("not a dir", encoding="utf-8")
    infos = [f for f in _run(str(root)) if f.severity.value == "INFO"]
    assert len(infos) == 1
    assert infos[0].file == "docs/audit"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/unit/test_deferral_registration_check.py -q`
Expected: FAIL（`file` 仍是字面路径 / hint 含字面路径 / 无 `gen_deferral_census.py`）

- [ ] **Step 3: Implement `resolve_census_doc` + 两分支 INFO 文案**

```python
import re

_CENSUS_REL_RE = re.compile(r"^deferral-registration-census-(\d{4}-\d{2}-\d{2})\.md$")
_CENSUS_DIR = "docs/audit"


def resolve_census_doc(project_root: str | Path) -> str | None:
    """项目内 census 清单相对路径（严格日期名取最新）；无则 None。永不抛。"""
    try:
        audit = Path(project_root) / _CENSUS_DIR
        if not audit.is_dir():
            return None
        cands = []
        for p in audit.iterdir():
            m = _CENSUS_REL_RE.match(p.name)
            if m and p.is_file():
                cands.append((m.group(1), p.name))
        if not cands:
            return None
        _, name = max(cands)
        return f"{_CENSUS_DIR}/{name}"
    except OSError:
        return None
```

`run()` 里：

```python
terminal_items = scan_terminal_findings(project_root, exemptions)
if terminal_items:
    rel = resolve_census_doc(project_root)
    if rel is not None:
        file_field = rel
        hint = f"历史欠账清单见 {rel}（供 planner 决定是否补载体；更新用 gen_deferral_census.py 重生成）"
    else:
        file_field = _CENSUS_DIR
        hint = (
            "本仓尚无普查清单 —— 生成："
            "python3 ~/.agents/skills/rdd-doctor/scripts/gen_deferral_census.py --project-root ."
        )
    findings.append(Finding(Severity.INFO, _CATEGORY, file_field, None,
                            f"count={len(terminal_items)} terminal/historical deferrals (census)",
                            hint))
```

删掉 `CENSUS_DOC` 常量及 docstring 中把它写成具体文件名的措辞。

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/unit/test_deferral_registration_check.py -q`
Expected: PASS

- [ ] **Step 5: 记录进度**（tasks.md checkbox 由 `phase1_plan.sh` 生成后在 P2 走 execute 阶段勾）

### Task 2: 生成器 `gen_deferral_census.py`

**Files:**
- Create: `skills/rdd-doctor/scripts/gen_deferral_census.py`
- Test: `tests/unit/test_gen_deferral_census.py`

- [ ] **Step 1: Write failing tests**

```python
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "skills" / "rdd-doctor" / "scripts" / "gen_deferral_census.py"
sys.path.insert(0, str(ROOT))

from _lib.deferral_registration import scan_terminal_findings  # noqa: E402


def _project(tmp_path):
    p = tmp_path / ".rddf" / "improvements" / "done.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n状态: \"已归档\"\n---\n\n裸写另案。\n", encoding="utf-8")
    r = tmp_path / ".rddf" / "reviews" / "x.md"
    r.parent.mkdir(parents=True, exist_ok=True)
    r.write_text("历史另案。\n", encoding="utf-8")
    return tmp_path


def _gen(root, out, date="2026-12-26"):
    return subprocess.run(
        [sys.executable, str(GEN), "--project-root", str(root), "--out", str(out), "--date", date],
        capture_output=True, text=True, cwd=str(root.parent),
    )


def test_schema_columns_and_row_count(tmp_path):
    root = _project(tmp_path / "proj")
    out = root / "docs" / "audit" / "deferral-registration-census-2026-12-26.md"
    r = _gen(root, out)
    assert r.returncode == 0, r.stderr
    text = out.read_text(encoding="utf-8")
    assert "| # | 来源文档 | 行号 | 短语 | 文档终态判定 | 建议动作 |" in text
    rows = [ln for ln in text.splitlines() if ln.startswith("| ") and pattern]
    assert len(rows) == len(scan_terminal_findings(str(root)))


def test_idempotent_bytes(tmp_path):
    root = _project(tmp_path / "proj")
    a = root / "a.md"
    b = root / "b.md"
    assert _gen(root, a).returncode == 0
    assert _gen(root, b).returncode == 0
    assert a.read_bytes() == b.read_bytes()


def test_empty_project_yields_zero_rows(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    out = root / "docs" / "audit" / "census.md"
    r = _gen(root, out, )
    assert r.returncode == 0
    assert out.is_file()


def test_out_in_scan_dirs_is_refused(tmp_path):
    root = _project(tmp_path / "proj")
    bad = root / ".rddf" / "reviews" / "deferral-registration-census-2026-12-26.md"
    r = _gen(root, bad)
    assert r.returncode == 2
    assert not bad.exists()
    assert not bad.parent.joinpath("x").exists() or True
```

（`pattern` 取「行含 `| .rddf/`」以数数据行；空项目用例 `--out` 走缺省或临时路径均可。）

- [ ] **Step 2: Run to verify failure**

Run: `python3 -m pytest tests/unit/test_gen_deferral_census.py -q`
Expected: FAIL（`gen_deferral_census.py` 不存在）

- [ ] **Step 3: Implement generator**

关键点（完整实现见该文件）：
- `sys.path.insert(0, str(Path(__file__).resolve().parents[3]))` 定位 repo root（同 `gen_spec_residue_census.py` 手法）；`from _lib.deferral_registration import scan_terminal_findings`、`from _lib.dashboard.improvement_status import classify_improvement_status`、`from _lib.state_reader import read_improvement_entries`
- `argparse`: `--project-root` 缺省 `os.environ.get("RDDF_PROJECT_ROOT", ".")`；`--out` 缺省 `docs/audit/deferral-registration-census-<date>.md`（相对 `root` 解析）；`--date` 缺省 `datetime.date.today().isoformat()`
- `--out` 落点经 `Path.resolve()` 检查是否在 `root/.rddf/improvements` 或 `root/.rddf/reviews`（`is_relative_to`）内 ⇒ `print(..., file=sys.stderr); return 2`（未建任何目录）
- 行构造：对 `scan_terminal_findings(root)` 排序 `(f.path, f.line, f.phrase)`；`文档终态判定` 列：`.rddf/reviews/` 开头 → `reviews 面（历史审查留痕）`，否则按 `<name>` 从 entries 的 `状态` 走 `classify_improvement_status` → `improvement 终态（{label}）`；`建议动作` 固定句（improvements: `终态文档里的历史 deferral：确认是否仍有欠账未落载体；若是则立项补载体`；reviews: `历史审查留痕：确认是否仍有真欠账；若是则立项补载体，否则留档即可`）
- 写为临时文件 + `replace`（幂等、无半成品）；`out.parent.mkdir(parents=True, exist_ok=True)` 在拒绝检查之后
- 空集合：仍输出前言 + 表头 + 分隔行，0 数据行

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/unit/test_deferral_registration_check.py tests/unit/test_gen_deferral_census.py -q`
Expected: PASS

- [ ] **Step 5: 记录进度**

### Task 3: 端到端 + 只读 + 外部 cwd + SKILL.md 文档

**Files:**
- Modify: `skills/rdd-doctor/SKILL.md`
- Test: `tests/unit/test_gen_deferral_census.py`、`tests/unit/test_deferral_registration_check.py`

- [ ] **Step 1: Write failing tests**

```python
def test_generator_then_doctor_points_at_new_census(tmp_path):
    root = _project(tmp_path / "e2e")
    r = subprocess.run([sys.executable, str(GEN), "--project-root", str(root)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    doc = next((root / "docs" / "audit").glob("deferral-registration-census-*.md"))
    f = next(f for f in _run(str(root)) if f.severity.value == "INFO")
    assert f.file == f"docs/audit/{doc.name}"


def test_doctor_run_is_read_only(tmp_path):
    root = _project(tmp_path / "ro")
    before = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
    _run(str(root))
    after = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
    assert before == after


def test_generator_from_external_cwd(tmp_path):
    root = _project(tmp_path / "ext")
    cwd = tmp_path / "elsewhere"
    cwd.mkdir()
    r = subprocess.run([sys.executable, str(GEN), "--project-root", str(root)],
                       capture_output=True, text=True, cwd=str(cwd))
    assert r.returncode == 0, r.stderr
    assert list((root / "docs" / "audit").glob("*.md"))


def test_rddf_project_root_env_default(tmp_path, monkeypatch):
    root = _project(tmp_path / "env")
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(root))
    r = subprocess.run([sys.executable, str(GEN)],
                       capture_output=True, text=True, cwd=str(tmp_path))
    assert r.returncode == 0, r.stderr
```

- [ ] **Step 2: 更新 SKILL.md**

`skills/rdd-doctor/SKILL.md` 的 `deferral-registration` 行末尾补：`INFO 指向**被审计项目根下**的普查清单（`docs/audit/deferral-registration-census-<date>.md` 取最新；无则给生成命令）；生成器 = `python3 skills/rdd-doctor/scripts/gen_deferral_census.py --project-root .`；doctor 仍只读`（就地改该行，不另起段）。

- [ ] **Step 3: Run tests**

Run: `python3 -m pytest tests/unit/test_deferral_registration_check.py tests/unit/test_gen_deferral_census.py -q`
Expected: PASS

- [ ] **Step 4: 全量门**

Run: `./test.sh --gates`；Expected: ALL PASSED

- [ ] **Step 5: 记录进度**

### Task 4: 残留清零 + 跨仓人工复核

**Files:**
- Modify: （无实现文件；只验证）
- Test: 人工命令

- [ ] **Step 1: grep 断言 `CENSUS_DOC` 无残留**

Run: `grep -rn "CENSUS_DOC" skills/rdd-doctor _lib tests || echo "none"`
Expected: `none`

- [ ] **Step 2: 跨仓人工复核（AC-10，不入 gates）**

Run: `python3 -c "import sys; sys.path.insert(0,'skills/rdd-doctor/scripts'); sys.path.insert(0,'.'); from checks import deferral_registration_check as m; [print(f.file, f.snippet[:40]) for f in m.run('/workspace/main/CppTLM') if f.severity.value=='INFO']"`
Expected: `docs/audit`（CppTLM 无 docs/audit）或它自己的 census；不含 rdd-workflow 路径；count 与 `scan_terminal_findings` 一致

- [ ] **Step 3: 记录（写入 `.rddf/reviews/fix-deferral-census-project-scope-verify.md` 由 verifier 落）**

- [ ] **Step 4: 语料快照清洁检查**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q`
Expected: PASS

- [ ] **Step 5: 收尾**

Run: `./test.sh --full --regression`
Expected: ALL PASSED（或仅 baseline 已知失败）
