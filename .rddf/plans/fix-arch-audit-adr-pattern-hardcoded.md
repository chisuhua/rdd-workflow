# fix-arch-audit-adr-pattern-hardcoded Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** doctor 的 arch-audit 与 `_lib/adr_catalog` 共用同一个 ADR 文件发现函数（`discover_adr_files`），小写命名仓不再被判 0 份 ADR，`latest` 编号也正确。

**Architecture:** 在 `_lib/adr_catalog.py` 新增 `discover_adr_files(project_root, adr_dir=None, adr_pattern=None)`：目录来源 = handoff `adr_dir` ⇒ `docs/adr`；模式来源 = handoff `adr_pattern`（仅当它像 glob 且有命中）⇒ 候选序列 `ADR-*.md` → `adr-*.md` 取第一个有命中的。`arch_audit_check._check_adr_inventory` 与 `scan_adr_catalog`（无 regex 覆盖路径）都消费它；arch_audit 的编号正则改为大小写不敏感。不动 `arch_done_gate.sh`。

**Tech Stack:** Python 3.9+（stdlib pathlib/re/json），pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/adr_catalog.py` | 新增 `discover_adr_files`；`scan_adr_catalog` 在无 regex 覆盖时改用该发现结果 |
| `skills/rdd-doctor/scripts/checks/arch_audit_check.py` | `_check_adr_inventory` 改用 `discover_adr_files`；编号正则大小写不敏感 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_arch_audit_check.py` | 小写仓、大写仓不回归、三条回退、混存仓 + 跨消费者一致性 |
| `tests/unit/test_adr_catalog.py` | `discover_adr_files` 直测 + `scan_adr_catalog` 小写仓 |

---

### Task 1: `discover_adr_files` 单一发现函数

**Files:**
- Modify: `_lib/adr_catalog.py`
- Test: `tests/unit/test_adr_catalog.py`

- [x] **Step 1: Write the failing test**
  - `test_discover_adr_files_lowercase_handoff`：临时仓 `docs/adr/adr-0001-x.md` + `.rddf/state/.arch-handoff.json` 写 `{"adr_dir": "docs/adr", "adr_pattern": "adr-*.md"}` ⇒ 返回文件数 1、模式 `adr-*.md`；
  - `test_discover_adr_files_fallback_missing_handoff`：无 handoff + `docs/adr/adr-0001-x.md` ⇒ 候选回退命中 1；
  - `test_discover_adr_files_fallback_empty_and_invalid_pattern`：`adr_pattern` 为 `""` 或 `"^adr-\\d{4}"` ⇒ 回退候选探测命中；
  - `test_discover_adr_files_mixed_candidates_take_uppercase`：`ADR-0001-x.md`、`ADR-0002-y.md`、`adr-0003-z.md` ⇒ 取大写那类（2 个）。
- [x] **Step 2: Run test to verify it fails**
  `python3 -m pytest tests/unit/test_adr_catalog.py -q -k discover_adr_files` ⇒ FAIL（ImportError）。
- [x] **Step 3: Write minimal implementation**
  `_ADR_CANDIDATE_GLOBS = ("ADR-*.md", "adr-*.md")`；`_read_arch_handoff_doc(project_root)`；`discover_adr_files(project_root, adr_dir=None, adr_pattern=None) -> tuple[Path, list[Path], str | None]`（目录优先显式参数 > handoff `adr_dir` > `docs/adr`；pattern 含通配符且 glob 有命中才用，否则候选序列取第一个有命中的；空目录/无命中返回 `[]`）。
- [x] **Step 4: Run test to verify it passes** — 同一命令全绿。
- [x] **Step 5: Defer commit**。

### Task 2: `arch_audit_check` 消费发现函数

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/arch_audit_check.py`
- Test: `tests/unit/test_arch_audit_check.py`

- [x] **Step 1: Write the failing test**
  1. `test_adr_inventory_lowercase_repo_honors_handoff_pattern`（AC-1）：临时仓 `docs/adr/adr-0001-x.md` + handoff `{"adr_dir":"docs/adr","adr_pattern":"adr-*.md"}` ⇒ INFO 摘要含 `1 ADRs` 且 `latest: ADR-0001`；
  2. `test_adr_inventory_uppercase_repo_unchanged`（AC-2）：`ADR-0001-x.md` ⇒ 1 ADRs / latest ADR-0001 / INFO；
  3. `test_adr_inventory_handoff_fallbacks`（AC-3）：handoff 缺失 / `adr_pattern` 空串 / `^adr-\d{4}` ⇒ 不抛异常且回退探测命中；
  4. `test_adr_inventory_mixed_candidates_and_catalog_agree`（AC-4）：混存仓 2 大写 + 1 小写 ⇒ 摘要数 = 2 == len(scan_adr_catalog(...))。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_arch_audit_check.py -q` ⇒ 新增用例红（小写仓数 0 / latest ADR-0000）。
- [x] **Step 3: Write minimal implementation**
  `sys.path` 注入包根 + `from _lib.adr_catalog import discover_adr_files`；`_check_adr_inventory` 用 `(adr_dir, adr_files, used_pattern) = discover_adr_files(project_root)`；编号正则 `re.match(r"ADR-(\d{4})-", name, re.IGNORECASE)`；0 份时文案附「(tried patterns: ADR-*.md / adr-*.md)」。
- [x] **Step 4: Run test to verify it passes** — 同一命令全绿。
- [x] **Step 5: Defer commit**。

### Task 3: `scan_adr_catalog` 接入同一发现函数

**Files:**
- Modify: `_lib/adr_catalog.py`
- Test: `tests/unit/test_adr_catalog.py`

- [x] **Step 1: Write the failing test**
  - `test_scan_adr_catalog_lowercase_repo_uses_discovery`：临时仓 `docs/adr/adr-0001-x.md` + handoff `adr_pattern: adr-*.md` ⇒ `{"ADR-0001"}`；
  - 既有大写/数字位数/regex 覆盖用例保持不变。
- [x] **Step 2: Run test to verify it fails** — 新用例红（旧代码只 `glob("ADR-*.md")`）。
- [x] **Step 3: Write minimal implementation**
  `scan_adr_catalog` 在 `adr_pattern` 显式/`project.yaml` regex 均无时改用 `discover_adr_files` 的 files（保留显式 regex 的旧路径）；默认匹配大小写不敏感（`re.compile(ADR_PATTERN.pattern, re.IGNORECASE)`），使 `adr-0001-x.md` ⇒ `ADR-0001`。
- [x] **Step 4: Run test to verify it passes** — `python3 -m pytest tests/unit/test_adr_catalog.py tests/unit/test_arch_audit_check.py -q` 全绿。
- [x] **Step 5: Defer commit**。

### Task 4: 判别力自证 + 回归

- [x] **Step 1: AC-5 判别力** —— 临时把 `_check_adr_inventory` 还原为只 `glob("ADR-*.md")` ⇒ AC-1 / AC-4 用例变红；恢复。
- [x] **Step 2: 回归** —— `python3 -m pytest tests/unit/ -q`（无新增失败）；`./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
