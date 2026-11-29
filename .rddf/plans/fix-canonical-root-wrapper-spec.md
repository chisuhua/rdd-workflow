# fix-canonical-root-wrapper-spec Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md` 的 git-probe 语义与**已落地的 canonical-root 契约与实现**一致（1 个 requirement 正文 + 1 个场景块），并把该 spec 纳入**常驻漂移守卫**。

**Architecture:** delta 由**已修复**的生成器产出 ⇒ 正文 = 作者正文；载体是单行 ⇒ `modifies: <cap>` 与正文同行 ⇒
生成后一次**机械变换**拆成独立行（CI 的 `validate_delta_targets.py` 靠它解析 target）。
自检脚本 `tests/scripts/check_canonical_root_spec_alignment.py` 已参数化 ⇒ 两份 change 共用。
主 spec 要到归档才更新 ⇒ allowlist 守卫与主 spec 改动**同进归档后的收口 commit**。

**Tech Stack:** python 3.12（pytest）、openspec 1.14.3、bash（门）。

**参考：** `openspec/changes/fix-canonical-root-wrapper-spec/design.md`（D-1…D-5）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md` | **唯一产物**：1 个 requirement 正文 + 1 个场景块（归档时由 delta 应用） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_resolve_project_root_toplevel_allowlist.py` | **常驻漂移守卫**：TARGETS 加入本 spec |
| `tests/unit/test_spec_requirement_length.py` | `FROZEN_TOTAL` -1、`FROZEN_VERY_LONG` 删 1 条 |

### Change artifacts（`openspec_tracked=false` ⇒ 不落 git）

| File | Responsibility |
|---|---|
| `openspec/changes/fix-canonical-root-wrapper-spec/specs/add-skill-layer-resolve-project-root-helper/spec.md` | MODIFIED delta（生成器产出 + `modifies:` 拆行变换） |

---

### Task 1: delta + `modifies:` 拆行变换

**Files:**
- Modify: `openspec/changes/fix-canonical-root-wrapper-spec/specs/add-skill-layer-resolve-project-root-helper/spec.md`

- [ ] **Step 1: 确认 delta 落点目录名 = capability 名**

```bash
ls openspec/changes/fix-canonical-root-wrapper-spec/specs/
```
Expected: 只有 `add-skill-layer-resolve-project-root-helper/`（拼错 ⇒ openspec 会**新建** capability）

- [ ] **Step 2: 记录变换前基线**

```bash
D=openspec/changes/fix-canonical-root-wrapper-spec/specs/add-skill-layer-resolve-project-root-helper/spec.md
grep -c '^modifies:' "$D"      # 期望 1（同行形态）
grep -c '^#### Scenario:' "$D" # 期望 3（既有场景全在）
```

- [ ] **Step 3: 执行机械变换（design D-3）**

```bash
python3 - <<'PY'
import pathlib, re
p = pathlib.Path("openspec/changes/fix-canonical-root-wrapper-spec/specs/add-skill-layer-resolve-project-root-helper/spec.md")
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
python3 _lib/validate_delta_targets.py fix-canonical-root-wrapper-spec   # 期望 exit 0
python3 tests/scripts/check_canonical_root_spec_alignment.py add-skill-layer-resolve-project-root-helper   # 期望 exit 0
```

- [ ] **Step 5: Defer commit**

---

### Task 2: 归档前 fail-fast 自检（AC1–AC4 的 delta 侧）

**Files:**
- Test: `tests/scripts/check_canonical_root_spec_alignment.py`（已参数化）

- [ ] **Step 1: 跑自检（两份 capability 都过）**

```bash
python3 tests/scripts/check_canonical_root_spec_alignment.py
python3 tests/scripts/check_canonical_root_spec_alignment.py add-skill-layer-resolve-project-root-helper
```
Expected: 两行都 ✅（姊妹 change 的判据不因参数化而回归）

- [ ] **Step 2: 模拟归档 ⇒ 实测「归档后」状态（very-long / 场景列表 / 残留表述）**

```bash
python3 - <<'PY'
import pathlib, re, shutil, subprocess, tempfile, json
REPO = pathlib.Path(".").resolve()
CAP = "add-skill-layer-resolve-project-root-helper"
delta = (REPO/"openspec"/"changes"/"fix-canonical-root-wrapper-spec"/"specs"/CAP/"spec.md").read_text()
main_t = (REPO/"openspec"/"specs"/CAP/"spec.md").read_text()
def blocks(t):
    return {m.group(1): m.group(0) for m in re.finditer(r"^### Requirement: (.+?)\s*$(.*?)(?=^### Requirement:|^## |\Z)", t, re.M|re.S)}
db, mb = blocks(delta), blocks(main_t)
new = main_t
for req, blk in db.items():
    new = new.replace(mb[req], blk)
with tempfile.TemporaryDirectory() as td:
    dst = pathlib.Path(td)/"openspec"
    shutil.copytree(REPO/"openspec"/"specs", dst/"specs")
    (dst/"specs"/CAP/"spec.md").write_text(new, encoding="utf-8")
    shutil.copy2(REPO/"openspec"/"config.yaml", dst/"config.yaml")
    r = subprocess.run(["openspec","validate","--all","--json"], cwd=td, capture_output=True, text=True)
    d = json.loads(r.stdout)
    vl = [i for it in d.get("items",[]) for i in it.get("issues",[]) if "very long" in i.get("message","")]
    print("very-long 命中总数:", len(vl), "（期望 60 = 61 - 1）")
print("残留 toplevel 表述:", [l.strip()[:100] for l in new.split("\n") if "toplevel" in l])
PY
```

- [ ] **Step 3: 确认两项**

Expected: `very-long 命中总数: 60`；`残留 toplevel 表述: []`（该 spec 的场景标题不含 toplevel ⇒ 归档后零残留）

- [ ] **Step 4: Defer commit**

---

### Task 3: 门（归档前）

**Files:**
- Modify: `tests/fixtures/proposals_corpus_snapshot.json`

- [ ] **Step 1: 语料快照刷新 + improvement 入库**

```bash
python3 tests/fixtures/refresh_proposals_corpus_snapshot.py
python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q
git add .rddf/improvements/fix-canonical-root-wrapper-spec.md tests/fixtures/proposals_corpus_snapshot.json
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
- delta 是否只有生成器产出 + 机械变换的痕迹（无手改）？
- 是否有未登记的 deferral？

- [ ] **Step 5: Defer commit**

---

### Task 4: 归档 + 收口 commit

**Files:**
- Modify: `openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md`（**归档时**由 delta 应用）
- Modify: `tests/unit/test_resolve_project_root_toplevel_allowlist.py`（TARGETS 加本 spec）
- Modify: `tests/unit/test_spec_requirement_length.py`（`FROZEN_TOTAL` -1、删 1 条）

- [ ] **Step 1: 归档（P3）**

```bash
PROJECT_ROOT="$PWD" bash skills/rdd-builder/scripts/phase3_archive.sh fix-canonical-root-wrapper-spec
```

- [ ] **Step 2: 核对归档后的主 spec**

```bash
python3 tests/scripts/check_canonical_root_spec_alignment.py add-skill-layer-resolve-project-root-helper
git diff --stat openspec/specs/     # 期望恰 1 个文件
```

- [ ] **Step 3: allowlist 守卫加入本 spec（常驻）**

`tests/unit/test_resolve_project_root_toplevel_allowlist.py`：把
`"openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md"` 加进 `TARGETS`。

- [ ] **Step 4: very-long 冻结清单同步（-1）**

```bash
python3 -m pytest tests/unit/test_spec_requirement_length.py -q   # 预期红：集合少了 1 条
```
按失败信息把 `FROZEN_TOTAL` 61→60、`FROZEN_VERY_LONG` 删掉
`add-skill-layer-resolve-project-root-helper` 这一条 ⇒ 重跑应绿。

- [ ] **Step 5: 收口 commit（openspec_tracked=false ⇒ 必须显式提交）**

```bash
git add openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md \
        tests/unit/test_resolve_project_root_toplevel_allowlist.py \
        tests/unit/test_spec_requirement_length.py
git commit -m "fix(spec): canonical-root 契约面 —— add-skill-layer-resolve-project-root-helper 的 2 处旧表述改为 canonical root 三分支；allowlist 守卫覆盖本 spec；very-long 冻结清单 -1"
```
提交后 `git status --short openspec/specs/` 必须为空。

- [ ] **Step 6: 写验收报告**

`.rddf/reviews/fix-canonical-root-wrapper-spec-verify.md`（逐条判定 + 证据 + 遗留清扫）。

- [ ] **Step 7: Defer commit**

（收口 commit 已在 Step 5 完成。）
