# fix-canonical-root-contract-spec Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `openspec/specs/consolidate-resolve-project-root-helpers/spec.md` 的 git-probe 语义与**已落地的 canonical-root 契约与实现**一致（4 处 requirement 正文 + 4 个场景块），并把漂移判据变成**常驻 pytest**。

**Architecture:** delta 由**已修复**的生成器产出（`fix-spec-delta-modified-body-duplication`）⇒ 正文 = 作者正文（不再拼接旧正文）；
载体是单行 ⇒ `modifies: <cap>` 与正文同行 ⇒ 生成后一次**机械变换**拆成独立行（CI 的 `validate_delta_targets.py` 靠它解析 target）。
场景**标题**保留（改名会破坏场景守恒 ⇒ 会留下两条矛盾场景）。主 spec 要到归档才更新 ⇒ allowlist 守卫与主 spec 改动**同进归档后的收口 commit**。

**Tech Stack:** python 3.12（pytest）、openspec 1.14.3、bash（门）。

**参考：** `openspec/changes/fix-canonical-root-contract-spec/design.md`（D-1…D-5）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `openspec/specs/consolidate-resolve-project-root-helpers/spec.md` | **唯一产物**：4 个 requirement 正文 + 4 个场景块（归档时由 delta 应用） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_resolve_project_root_toplevel_allowlist.py` | **常驻漂移守卫**：TARGETS 加入本 capability 的主 spec |
| `tests/unit/test_spec_requirement_length.py` | `FROZEN_TOTAL` -1、`FROZEN_VERY_LONG` 删 1 条 |

### Change artifacts（`openspec_tracked=false` ⇒ 不落 git）

| File | Responsibility |
|---|---|
| `openspec/changes/fix-canonical-root-contract-spec/specs/consolidate-resolve-project-root-helpers/spec.md` | MODIFIED delta（生成器产出 + `modifies:` 拆行变换） |

---

### Task 1: 生成 delta + `modifies:` 拆行变换

**Files:**
- Modify: `openspec/changes/fix-canonical-root-contract-spec/specs/consolidate-resolve-project-root-helpers/spec.md`

- [ ] **Step 1: 确认 delta 已由生成器产出**

Run: `ls openspec/changes/fix-canonical-root-contract-spec/specs/`
Expected: 只有 `consolidate-resolve-project-root-helpers/` 一个目录（目录名 = capability 名，错名会让 openspec 新建 capability）

- [ ] **Step 2: 记录变换前基线**

```bash
D=openspec/changes/fix-canonical-root-contract-spec/specs/consolidate-resolve-project-root-helpers/spec.md
grep -c '^modifies:' "$D"      # 期望 4（同行形态）
grep -c '^#### Scenario:' "$D" # 期望 10（既有场景全在）
```

- [ ] **Step 3: 执行机械变换（design D-1）**

```bash
python3 - <<'PY'
import pathlib, re
p = pathlib.Path("openspec/changes/fix-canonical-root-contract-spec/specs/consolidate-resolve-project-root-helpers/spec.md")
out, n = [], 0
for ln in p.read_text(encoding="utf-8").split("\n"):
    m = re.match(r"^(modifies:\s*(\S+))\s+(.*)$", ln)
    if m:
        out += [m.group(1), "", m.group(3)]; n += 1
    else:
        out.append(ln)
p.write_text("\n".join(out), encoding="utf-8")
print("transformed:", n)
PY
```

- [ ] **Step 4: 验证**

```bash
D=openspec/changes/fix-canonical-root-contract-spec/specs/consolidate-resolve-project-root-helpers/spec.md
grep -c '^modifies:' "$D"      # 期望 4（现在是独立行）
python3 _lib/validate_delta_targets.py fix-canonical-root-contract-spec   # 期望 exit 0
```

- [ ] **Step 5: Defer commit**

---

### Task 2: 归档前 fail-fast 自检（AC1/AC2/AC3/AC4 的 delta 侧）

**Files:**
- Create: `tests/scripts/check_canonical_root_spec_alignment.py`（一次性自检脚本，tracked）

- [ ] **Step 1: 写自检脚本（红→绿）**

`tests/scripts/check_canonical_root_spec_alignment.py`：

```python
#!/usr/bin/env python3
"""canonical-root spec 对齐自检（归档前 fail-fast）。

判据（与 improvement 的 AC1–AC4 对齐）：
 1. delta 里每处 `toplevel` 必须命中登记 allowlist（`#### Scenario:` 标题行豁免）；
 2. 每个 requirement 的 `#### Scenario:` 标题**有序列表**与主 spec 归档前逐条相同（不追加新场景）；
 3. 4 个 invariant id 各出现一次 + 三分支关键词齐备；
 4. delta 的 `modifies:` 行指向本 change 要改的 capability。
"""
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
CHANGE = "fix-canonical-root-contract-spec"
CAPABILITY = "consolidate-resolve-project-root-helpers"
DELTA = REPO / "openspec" / "changes" / CHANGE / "specs" / CAPABILITY / "spec.md"
MAIN = REPO / "openspec" / "specs" / CAPABILITY / "spec.md"

ALLOWED = (
    "not the raw `git rev-parse --show-toplevel` output",
    "ADR-0033",
    "submodule",
)


def main() -> int:
    if not DELTA.is_file():
        print(f"❌ delta 不存在：{DELTA}")
        return 1
    text = DELTA.read_text(encoding="utf-8")
    lines = text.split("\n")
    offenders = []
    for i, ln in enumerate(lines, 1):
        if "toplevel" not in ln or ln.startswith("#### Scenario:"):
            continue
        if not any(a in ln for a in ALLOWED):
            offenders.append(f"D{i}: {ln.strip()[:120]}")
    if offenders:
        print("❌ delta 里存在未登记的 toplevel 表述：\n" + "\n".join(offenders))
        return 1

    main_text = MAIN.read_text(encoding="utf-8")
    for req in ("contract-file-defines-4-invariants", "bash-helper-satisfies-contract",
                "python-wrapper-satisfies-contract", "python-cli-satisfies-contract"):
        m = re.search(rf"^### Requirement: {req}\s*$(.*?)(?=^### Requirement:|^## |\Z)",
                      text, re.M | re.S)
        if not m:
            print(f"❌ delta 缺 requirement：{req}")
            return 1
        block = m.group(1)
        for kw in ("canonical project root", "main repo root", "submodule"):
            if kw not in block:
                print(f"❌ {req} 缺关键词：{kw}")
                return 1
    for inv in ("invariant_env_override", "invariant_git_probe",
                "invariant_cwd_fallback", "invariant_function_signature"):
        if text.count(inv) != 1:
            print(f"❌ invariant id 计数异常（期望 1）：{inv} = {text.count(inv)}")
            return 1

    # 场景守恒：delta 的场景集合 ⊆ 主 spec 的场景集合，且条数相同
    def scenarios(block_text: str) -> list[str]:
        return re.findall(r"^#### Scenario: (.+)$", block_text, re.M)

    for req in ("contract-file-defines-4-invariants", "bash-helper-satisfies-contract",
                "python-wrapper-satisfies-contract", "python-cli-satisfies-contract"):
        pat = rf"^### Requirement: {req}\s*$(.*?)(?=^### Requirement:|^## |\Z)"
        d = re.search(pat, text, re.M | re.S)
        mm = re.search(pat, main_text, re.M | re.S)
        if not mm:
            print(f"❌ 主 spec 缺 requirement：{req}")
            return 1
        if scenarios(d.group(1)) != scenarios(mm.group(1)):
            print(f"❌ {req} 的场景列表与主 spec 不一致：")
            print("   delta:", scenarios(d.group(1)))
            print("   main :", scenarios(mm.group(1)))
            return 1

    if f"modifies: {CAPABILITY}" not in text:
        print(f"❌ delta 缺 `modifies: {CAPABILITY}`")
        return 1
    print("✅ canonical-root spec 对齐自检通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: 跑它，确认在「主 spec 尚未更新」时按预期报场景差异**

Run: `python3 tests/scripts/check_canonical_root_spec_alignment.py`
Expected: 打印主 spec 与 delta 的场景列表差异并 exit 1（**这是预期的**：此时主 spec 还是旧版，
但**旧场景名**与 delta 的**新场景名**不同 ⇒ 说明 carrier 的场景名必须与主 spec 的既有名字一致）。

> ⚠️ 若此处报的是「场景名不同」，说明 carrier 用了**新**场景名 ⇒ 必须改用主 spec 的**既有**场景名
> （同名替换是唯一合法的替代方式；改名会留下两条矛盾场景）。

- [ ] **Step 3: 修正 carrier 的场景名（若 Step 2 报差异）**

把 improvement 的 `**语义要求**` 里每个场景名改成主 spec 的**既有**名字
（`contract file exists and is valid YAML` / `bash helper returns git toplevel` /
`python wrapper returns git toplevel (in git repo)` / `python CLI returns git toplevel`），
然后重跑 P0 的 delta 生成 + Task 1 的变换。

- [ ] **Step 4: 跑它，确认场景守恒判定可用**

Run: `python3 tests/scripts/check_canonical_root_spec_alignment.py`
Expected: 只剩「主 spec 未更新」这一个**预期内**差异被报出（或全绿，取决于场景名是否已对齐）

- [ ] **Step 5: Defer commit**

---

### Task 3: 门（归档前）

**Files:**
- Modify: `tests/fixtures/proposals_corpus_snapshot.json`（语料快照）

- [ ] **Step 1: 语料快照刷新 + improvement 入库**

```bash
python3 tests/fixtures/refresh_proposals_corpus_snapshot.py
python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q
git add .rddf/improvements/fix-canonical-root-contract-spec.md tests/fixtures/proposals_corpus_snapshot.json
```

- [ ] **Step 2: 跑门**

```bash
./test.sh --gates
openspec validate --all          # 期望 0 failed
python3 -m pytest tests/unit/ -q
```

- [ ] **Step 3: 全量回归**

```bash
./test.sh --full --regression
```
Expected: 全绿，或仅已登记的既有失败（8 条 verifier/skill-layer1 既有红）。

- [ ] **Step 4: 遗留清扫**

- 范围内是否有 TODO / 半截实现 / 临时脚本残留？
- delta 文件是否只有生成器产出 + 机械变换的痕迹（无手改）？
- 是否有未登记的 deferral？

- [ ] **Step 5: Defer commit**

---

### Task 4: 归档 + 收口 commit

**Files:**
- Modify: `openspec/specs/consolidate-resolve-project-root-helpers/spec.md`（**归档时**由 delta 应用）
- Modify: `tests/unit/test_resolve_project_root_toplevel_allowlist.py`（TARGETS 加主 spec）
- Modify: `tests/unit/test_spec_requirement_length.py`（`FROZEN_TOTAL` -1、删 1 条）

- [ ] **Step 1: 归档（P3）**

```bash
PROJECT_ROOT="$PWD" bash skills/rdd-builder/scripts/phase3_archive.sh fix-canonical-root-contract-spec
```

- [ ] **Step 2: 核对归档后的主 spec**

```bash
python3 tests/scripts/check_canonical_root_spec_alignment.py   # 期望全绿（此时主 spec 已更新）
git diff --stat openspec/specs/                                  # 期望恰 1 个文件
```

- [ ] **Step 3: allowlist 守卫加入主 spec（常驻）**

`tests/unit/test_resolve_project_root_toplevel_allowlist.py`：把
`"openspec/specs/consolidate-resolve-project-root-helpers/spec.md"` 加进 `TARGETS`，
并把「`#### Scenario:` 标题行豁免」写成显式规则（标题里的 `toplevel` 是守恒规则的已知代价）。

- [ ] **Step 4: very-long 冻结清单同步（-1）**

```bash
python3 -m pytest tests/unit/test_spec_requirement_length.py -q   # 预期红：集合少了 1 条
```
按失败信息把 `FROZEN_TOTAL` 62→61、`FROZEN_VERY_LONG` 删掉
`consolidate-resolve-project-root-helpers` 这一条 ⇒ 重跑应绿。

- [ ] **Step 5: 收口 commit（openspec_tracked=false ⇒ 必须显式提交）**

```bash
git add openspec/specs/consolidate-resolve-project-root-helpers/spec.md \
        tests/unit/test_resolve_project_root_toplevel_allowlist.py \
        tests/unit/test_spec_requirement_length.py
git commit -m "fix(spec): canonical-root 契约面 —— consolidate-resolve-project-root-helpers 的 4 处旧表述改为 canonical root 三分支；allowlist 守卫覆盖主 spec（常驻漂移检测）；very-long 冻结清单 -1"
```
提交后 `git status --short openspec/specs/` 必须为空。

- [ ] **Step 6: 写验收报告**

`.rddf/reviews/fix-canonical-root-contract-spec-verify.md`（逐条判定 + 证据 + 遗留清扫）。

- [ ] **Step 7: Defer commit**

（收口 commit 已在 Step 5 完成。）
