# fix-doctor-state-schema-root Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** state_schema_check 的 schema 解析改为「项目根 `_lib/schemas` 存在该文件 ⇒ 用它，否则回落包根 `_lib/schemas`」——spoke 仓不再报 3 条 `schema X not found`，且 state 校验真正执行。

**Architecture:** 抽出 `_resolve_schema_dir(project_root) -> Path`（项目根 `_lib/schemas` 存在 ⇒ resolve 后返回；否则返回 `_PACKAGE_ROOT/_lib/schemas`），并在 `run()` 里逐 schema 解析路径：项目根解析目录下有该文件 ⇒ 用它；否则用包内同名文件；两处都没有 ⇒ 报 `schema X not found in package`。不触碰 `resolve_real_lib_path`（公共 helper 语义正确）与 `_check_schema_version_metadata`（`:78` 恒死子检查属另案 backlog）。

**Tech Stack:** Python 3.9+（stdlib + jsonschema + referencing），pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/state_schema_check.py` | 新增 `_PACKAGE_SCHEMA_DIR` / `_resolve_schema_dir` / `_resolve_schema_file`；`run()` 换用后者 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_state_schema_check.py` | `_resolve_schema_dir` 三态（无 `_lib` / override / symlink）；无 `_lib` 临时项目零 `schema not found`；违规 iteration.json 产出 CRITICAL；override 生效；缺失 schema 报错 |

---

### Task 1: `_resolve_schema_dir` + 逐 schema 解析

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/state_schema_check.py`
- Test: `tests/unit/test_state_schema_check.py`

- [x] **Step 1: Write the failing test**
  在 `tests/unit/test_state_schema_check.py` 新增（import `_resolve_schema_dir`）：
  1. `test_resolve_schema_dir_falls_back_to_package` —— 空 `tmp_path`（无 `_lib/`）⇒ 返回值 `.resolve()` 等于包根 `_lib/schemas`（`Path(__file__).parents[2] / "_lib" / "schemas"`）；
  2. `test_resolve_schema_dir_project_override` —— `tmp_path/_lib/schemas/iteration_schema.json` 存在 ⇒ 返回值等于 `tmp_path/_lib/schemas`；
  3. `test_resolve_schema_dir_symlink_equivalence` —— `tmp_path/_lib` 是指向包根的 symlink ⇒ 返回值 `Path.resolve()` 后与包根同一份（`== 包根/_lib/schemas`）。
- [x] **Step 2: Run test to verify it fails**
  `python3 -m pytest tests/unit/test_state_schema_check.py -q -k resolve_schema_dir` ⇒ FAIL（ImportError: `_resolve_schema_dir` 不存在）。
- [x] **Step 3: Write minimal implementation**
  ```python
  _PACKAGE_SCHEMA_DIR = _PACKAGE_ROOT / "_lib" / "schemas"

  def _resolve_schema_dir(project_root: Path) -> Path:
      candidate = Path(project_root).resolve() / "_lib" / "schemas"
      if candidate.is_dir():
          return candidate.resolve()
      return _PACKAGE_SCHEMA_DIR.resolve()

  def _resolve_schema_file(project_root: Path, schema_name: str) -> Path | None:
      for base in (_resolve_schema_dir(project_root), _PACKAGE_SCHEMA_DIR.resolve()):
          p = base / schema_name
          if p.is_file():
              return p
      return None
  ```
  `run()` 中把 `resolve_real_lib_path(f"schemas/{schema_name}", project_root=project_root)` 换成
  `schema_path = _resolve_schema_file(project_root, schema_name)`；为 `None` 时报 WARNING
  `schema {schema_name} not found in package _lib/schemas`（fix_hint 指向包内 `_lib/schemas/<name>`，不再叫用户查 spoke 的 `_lib`）。
- [x] **Step 4: Run test to verify it passes**
  `python3 -m pytest tests/unit/test_state_schema_check.py -q` ⇒ 全绿（旧用例中 `_setup_real_lib_with_iteration_schema` 的临时 `_lib/schemas` 仍走 override 路径）。
- [x] **Step 5: Defer commit** —— 不在本步提交。

### Task 2: 无 `_lib` 项目零误报 + 校验真的执行

**Files:**
- Test: `tests/unit/test_state_schema_check.py`

- [x] **Step 1: Write the failing test**
  新增两条「无 `_lib`」项目用例（不建 `tmp_path/_lib/`）：
  1. `test_no_lib_project_no_schema_not_found` —— 写 `iteration.json`/`sessions.json`/`.cross-repo-deps-cache.json`（合法内容，用包内 schema 的必需字段）⇒ `run_check(project_root=tmp_path)` 中 **不存在** `schema ... not found` 的 finding；
  2. `test_no_lib_project_validation_actually_runs` —— `iteration.json` 写成 `{"version": 5, "changes": "not-a-list", ...}`（违反包内 `iteration_schema.json`）⇒ 存在 CRITICAL 校验失败 finding。
- [x] **Step 2: Run test to verify it fails**
  `python3 -m pytest tests/unit/test_state_schema_check.py -q -k no_lib_project` ⇒ FAIL（旧代码报 3 条 `schema ... not found`，第 2 条无 CRITICAL）。
- [x] **Step 3: Write minimal implementation**
  （由 Task 1 的实现覆盖；如需补充「包内没有该 schema 时」文案可调 `_resolve_schema_file`。）
- [x] **Step 4: Run test to verify it passes**
  同一命令 ⇒ 绿；并跑 `python3 -m pytest tests/unit/test_state_schema_check.py -q`。
- [x] **Step 5: Defer commit**。

### Task 3: 回归与判别力自证

**Files:**
- Test: `tests/unit/test_state_schema_check.py`

- [x] **Step 1: AC-5 判别力**
  临时把 `run()` 的解析还原为「`project_root` 下的 `_lib` 才查」等价旧行为（`resolve_real_lib_path`）⇒ Task 2 两条用例必须变红；确认后恢复新实现。
- [x] **Step 2: AC-4 回归**
  `bash skills/rdd-doctor/scripts/doctor.sh --category state`（本仓）⇒ 0 findings（与改前基线一致，恰新增 0 条）。
- [x] **Step 3: 全单元回归**
  `python3 -m pytest tests/unit/ -q --tb=short` ⇒ 无新增失败。
- [x] **Step 4: 全量门**（P3 前）`./test.sh --gates` ⇒ 绿。
- [x] **Step 5: Defer commit**。
