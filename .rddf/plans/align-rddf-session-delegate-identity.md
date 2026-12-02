# align-rddf-session-delegate-identity Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让项目侧 `rddf-session` 与治理仓 `pair.json` 分层对齐 —— 执行身份唯一权威归治理面（项目侧只读消费），工作流阶段状态留在项目侧，字段语义正名 + 旧记录兼容读。

**Architecture:** 新增中性落点的归一化函数（`_lib/session_normalize.py`，纯函数、幂等、不写回），在**两个读取入口**接入：`_store.read_unlocked()`（jsonschema 校验之前）与 `state_reader.read_sessions()`；schema 字段集把 `owner_opencode_session_id` 正名为 `execution_session_id` 并新增 3 个可选字段（`front_session_id` / `owner_source` / `execution_scope`），**不 bump version 整数**。owner 解析改为「先反查 `pair.json`（stateRoot ≠ PROJECT_ROOT）→ env 为真 → 降级链」，`execution_scope` 冻结于记录创建时；并发让位需**占槽态条目 + 会话命中**双条件。

**Tech Stack:** Python 3.11+（stdlib + jsonschema）、bash（hooks）、pytest、bats、openspec CLI 1.14.3。

**决策真源**：`docs/adr/ADR-0064-session-layering-contract.md`；**实施细节**：`openspec/changes/align-rddf-session-delegate-identity/design.md`（护栏 G-1 ~ G-7）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/session_normalize.py` | **新增** —— 归一化单一真源：`owner_opencode_session_id` → `execution_session_id` + 3 个可选字段默认值；纯函数、幂等、不写回 |
| `_lib/schemas/sessions_schema.json` | session 级 `properties` / `required` 正名 + 新增 3 字段；`version` 整数不变 |
| `skills/rddf-session/scripts/rddf_session_pkg/_store.py` | `read_unlocked` 在 jsonschema 校验**之前**接归一化 |
| `skills/rddf-session/scripts/rddf_session_pkg/_types.py` | `RddfSession` dataclass 字段名即序列化名 ⇒ 正名 + 3 个新字段 |
| `skills/rddf-session/scripts/rddf_session_pkg/_commands.py` | 冲突比较键 / `transfer_ownership` / `list_sessions(owner=…)` / 阶段单例让位分支 / 心跳超时过滤 |
| `skills/rddf-session/scripts/rddf_session_pkg/_binding.py` | 5 处 owner 比较与过滤改新字段名 |
| `skills/rddf-session/scripts/rddf_session_hooks.sh` | stateRoot 解析 + pair.json 反查 + owner_source 归一 + `front_session_id` / `execution_scope` 冻结 + close hook 取 outcome |
| `_lib/state_reader.py` | `read_sessions` 接归一化（第二个读取入口） |
| `_lib/workflow_synthesizer.py` / `_lib/dashboard/__init__.py` / `_lib/cli/monitor_cmd.py` / `_lib/cli/orchestrate_cmd.py` / `_lib/cli/session_show_cmd.py` / `_lib/cli/sessions_cmd.py` | 直读消费者的字段名迁移（`s.get(...)` 静默失效点） |
| `skills/rdd-doctor/scripts/checks/state_schema_check.py` | 校验前复用同一归一化函数 |
| `_lib/session.py` / `_lib/session_manager.py` / `_lib/session_base.py` / `_lib/session_stats.py` | **删除**（无生产调用方的僵尸层） |
| `docs/architecture/multi-session.md` | backing 指针修正 + 四类术语表 + events 不对称声明 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_session_normalize.py` | **新增** —— 归一化幂等 / 不写回 / 字段默认值 |
| `tests/unit/test_rddf_session.py` | 扩展 —— 兼容读、冲突比较、让位双条件、投影映射、免心跳 |
| `tests/unit/test_rddf_binding.py` | 扩展 —— binding owner 过滤走新字段名 |
| `tests/unit/test_sessions_schema_v3.py` | 扩展 —— schema 新字段 / required 正名 |
| `tests/integration/test_rddf_session_owner_stability.bats` | 扩展 —— `RDDF_OWNER_FROM` 取值归一 |
| `tests/integration/test_rddf_session_owner_aware.bats` | 扩展 —— 同上 + 反查不命中时的降级 |
| `tests/integration/test_rddf_session_concurrency.py` | 扩展 —— 让位三例 |

---

### Task 1: 归一化函数（单一真源）

**Files:**
- Create: `_lib/session_normalize.py`
- Create: `tests/unit/test_session_normalize.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_session_normalize.py
from _lib.session_normalize import normalize_session_record, normalize_sessions_document


def test_old_field_name_is_renamed_and_defaults_filled():
    rec = {"session_id": "rds_abc123abc123", "kind": "stage_builder",
           "owner_opencode_session_id": "ses_x", "state": "active"}
    out = normalize_session_record(rec)
    assert out["execution_session_id"] == "ses_x"
    assert "owner_opencode_session_id" not in out
    assert out["front_session_id"] is None
    assert out["owner_source"] is None
    assert out["execution_scope"] == "local"


def test_normalize_is_idempotent_and_pure():
    rec = {"owner_opencode_session_id": "ses_x"}
    once = normalize_session_record(rec)
    twice = normalize_session_record(once)
    assert once == twice
    assert rec == {"owner_opencode_session_id": "ses_x"}   # 入参未被改写
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_session_normalize.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named '_lib.session_normalize'`

- [ ] **Step 3: Write minimal implementation**

```python
# _lib/session_normalize.py
"""字段归一化单一真源（ADR-0064 Decision 5）。

纯函数、幂等、**不写回** —— 读路径在 jsonschema 校验之前调用。
"""
from __future__ import annotations

from typing import Any, Dict, List

OLD_OWNER_FIELD = "owner_opencode_session_id"
NEW_OWNER_FIELD = "execution_session_id"


def normalize_session_record(rec: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(rec)
    if NEW_OWNER_FIELD not in out and OLD_OWNER_FIELD in out:
        out[NEW_OWNER_FIELD] = out[OLD_OWNER_FIELD]
    out.pop(OLD_OWNER_FIELD, None)
    out.setdefault("front_session_id", None)
    out.setdefault("owner_source", None)
    out.setdefault("execution_scope", "local")
    return out


def normalize_sessions_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(doc)
    sessions: List[Dict[str, Any]] = out.get("sessions") or []
    out["sessions"] = [normalize_session_record(s) for s in sessions]
    return out
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_session_normalize.py -v`
Expected: PASS

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

### Task 2: schema 字段集正名 + `_store` 接入归一化

**Files:**
- Modify: `_lib/schemas/sessions_schema.json`
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_store.py`
- Test: `tests/unit/test_sessions_schema_v3.py`

- [ ] **Step 1: Write the failing test**

```python
# 追加到 tests/unit/test_sessions_schema_v3.py
import json
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[2] / "_lib" / "schemas" / "sessions_schema.json"


def test_schema_requires_new_owner_field_and_allows_new_optionals():
    s = json.loads(SCHEMA.read_text())
    sess = s["properties"]["sessions"]["items"]
    assert "execution_session_id" in sess["required"]
    assert "owner_opencode_session_id" not in sess["required"]
    for f in ("front_session_id", "owner_source", "execution_scope"):
        assert f in sess["properties"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_sessions_schema_v3.py -k new_owner_field -v`
Expected: FAIL（`execution_session_id` not in required）

- [ ] **Step 3: Write minimal implementation**

- `sessions_schema.json`：session 级 `properties` 中 `owner_opencode_session_id` 改名 `execution_session_id`，新增 `front_session_id`（`["string","null"]`）、`owner_source`（`string` enum 七值）、`execution_scope`（`string` enum `delegate|local`）；`required` 同步改名；**`version` 整数不动**。
- `_store.py::read_unlocked`：json 载入后、jsonschema 校验前调用 `normalize_sessions_document(data)`；⚠ **不写回**（护栏 G-1）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_sessions_schema_v3.py -v`
Expected: PASS

- [ ] **Step 5: Defer commit**

### Task 3: pkg 内迁移（dataclass / 冲突比较 / binding）

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_types.py`
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_commands.py`
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_binding.py`
- Test: `tests/unit/test_rddf_session.py`, `tests/unit/test_rddf_binding.py`

- [ ] **Step 1: Write the failing test**

```python
# 追加到 tests/unit/test_rddf_session.py
from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession


def test_session_record_uses_execution_session_id():
    s = RddfSession(session_id="rds_abc123abc123", kind="stage_builder",
                    execution_session_id="ses_x")
    d = s.to_dict()
    assert d["execution_session_id"] == "ses_x"
    assert "owner_opencode_session_id" not in d
    assert d["execution_scope"] == "local"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session.py -k execution_session_id -v`
Expected: FAIL（`TypeError: unexpected keyword argument 'execution_session_id'`）

- [ ] **Step 3: Write minimal implementation**

- `_types.py`：`RddfSession` 字段改名 + 新增 3 个字段（默认 `None` / `None` / `"local"`）。
- `_commands.py`：同 kind 冲突比较键、`transfer_ownership`、`list_sessions(owner=…)` 的内部字段改新名（**对外参数名保持 `owner`**）。
- `_binding.py`：5 处 owner 引用改新名。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session.py tests/unit/test_rddf_binding.py -v`
Expected: PASS

- [ ] **Step 5: Defer commit**

### Task 4: 直读消费者 + doctor + CLI

**Files:**
- Modify: `_lib/state_reader.py`, `_lib/workflow_synthesizer.py`, `_lib/dashboard/__init__.py`, `_lib/cli/monitor_cmd.py`, `_lib/cli/orchestrate_cmd.py`, `_lib/cli/session_show_cmd.py`, `_lib/cli/sessions_cmd.py`
- Modify: `skills/rdd-doctor/scripts/checks/state_schema_check.py`
- Test: `tests/unit/test_rddf_session.py`, `tests/unit/test_doctor_main.py`

- [ ] **Step 1: Write the failing test**

```python
# 追加到 tests/unit/test_rddf_session.py
from _lib.state_reader import read_sessions


def test_read_sessions_normalizes_legacy_owner_field(tmp_path, monkeypatch):
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True)
    (state / "sessions.json").write_text(json.dumps({
        "version": 1,
        "sessions": [{"session_id": "rds_abc123abc123", "kind": "stage_builder",
                      "owner_opencode_session_id": "ses_x", "state": "active",
                      "started_at": "2026-12-02T00:00:00+00:00",
                      "last_heartbeat": "2026-12-02T00:00:00+00:00"}],
    }))
    monkeypatch.chdir(tmp_path)
    sessions = read_sessions(str(tmp_path))
    assert sessions[0]["execution_session_id"] == "ses_x"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session.py -k read_sessions_normalizes -v`
Expected: FAIL（读到的记录没有 `execution_session_id`）

- [ ] **Step 3: Write minimal implementation**

- `_lib/state_reader.py::read_sessions`：接入 `normalize_sessions_document`（第二个读取入口 ⇒ 所有下游消费者语义自动正确）。
- 各消费者：字段名改新名；`sessions_cmd.py` 的表格列与 show 输出同步。
- `state_schema_check.py`：校验前复用同一归一化函数（存量 v1 记录不再被判 CRITICAL）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session.py tests/unit/test_doctor_main.py -v`
Expected: PASS

- [ ] **Step 5: Defer commit**

### Task 5: owner 解析（stateRoot + 反查 + 取值归一）

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_hooks.sh`
- Test: `tests/integration/test_rddf_session_owner_stability.bats`, `tests/integration/test_rddf_session_owner_aware.bats`

- [ ] **Step 1: Write the failing test**

```bash
# 追加到 tests/integration/test_rddf_session_owner_stability.bats
@test "owner_source uses the seven-value vocabulary (cache/proc/shell_pid)" {
  printf 'cached-owner-xyz\tproc-cmdline\n' > "$HOME/.cache/rddf-session-owner"
  source "$PROJECT_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh"
  RDDF_OWNER="" RDDF_OWNER_FROM=""
  _rddf_resolve_owner
  [ "$RDDF_OWNER_FROM" = "proc" ]
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_rddf_session_owner_stability.bats`
Expected: FAIL（实际为 `proc-cmdline`）

- [ ] **Step 3: Write minimal implementation**

- 新增 stateRoot 解析函数（`--git-common-dir` → dirname；`--show-superproject-working-tree` 非空 ⇒ superproject；不可得 ⇒ workRoot；非 git ⇒ 路径本身）—— ⚠ **不得复用 `PROJECT_ROOT`**（护栏 G-5）。
- 新增 pair.json 反查（`work_root` 相等 + `state ∈ {dispatching, active}`；多条目取第一个；**fail-open**，护栏 G-6）。
- owner 取值：env > pair_lookup > 降级链；`RDDF_OWNER_FROM` / `OPENCODE_SESSION_ID_FROM` 字面量归一到七值词表。
- 落盘 `front_session_id` 与 `execution_scope`（创建时冻结）。

- [ ] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_rddf_session_owner_stability.bats tests/integration/test_rddf_session_owner_aware.bats`
Expected: PASS

- [ ] **Step 5: Defer commit**

### Task 6: 并发让位（双条件）

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_commands.py`
- Test: `tests/integration/test_rddf_session_concurrency.py`

- [ ] **Step 1: Write the failing test**

```python
# 追加到 tests/integration/test_rddf_session_concurrency.py
def test_idle_pair_entry_does_not_release_stage_singleton(...):
    """仅存在 idle 残留条目 ⇒ 阶段单例仍拦（护栏：不让并发控制真空）。"""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/integration/test_rddf_session_concurrency.py -v`
Expected: FAIL（当前无让位判定 / 行为不符）

- [ ] **Step 3: Write minimal implementation**

`_commands.py::create_session` 的 stage-level singleton 分支前插入让位判定：pair.json 有本 workRoot **占槽态**条目 **且** 当前会话 owner 命中该条目 ⇒ 跳过拦截；否则照旧。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/integration/test_rddf_session_concurrency.py -v`
Expected: PASS

- [ ] **Step 5: Defer commit**

### Task 7: 状态投影 + delegate 免心跳

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_hooks.sh`
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_commands.py`
- Test: `tests/unit/test_rddf_session.py`

- [ ] **Step 1: Write the failing test**

```python
# 追加到 tests/unit/test_rddf_session.py
def test_delegate_scope_record_is_not_orphaned_by_heartbeat_timeout(...):
    """execution_scope == "delegate" 的记录超过心跳阈值仍不转 orphaned。"""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session.py -k delegate_scope -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

- `check_heartbeat_timeouts`：过滤 `execution_scope == "delegate"` 的记录。
- `rddf_session_hook_close`：按 owner 查治理面 `ledger.jsonl` 的 outcome ⇒ 映射 `succeeded`/`unverified`/`blocked`（查不到 ⇒ completed）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session.py -v`
Expected: PASS

- [ ] **Step 5: Defer commit**

### Task 8: 僵尸层清理

**Files:**
- Delete: `_lib/session.py`, `_lib/session_manager.py`, `_lib/session_base.py`, `_lib/session_stats.py`
- Modify: `tests/integration/test_phase2_python_imports.py`, `skills/_lib/README.md`, `skills/_lib/INDEX.md`, `tools/phase2_path_migrator.py`
- Delete: `tests/unit/test_session.py`, `tests/unit/test_session_manager.py`, `tests/unit/test_session_stats.py`, `tests/unit/test_session_metrics.py`
- Test: `tests/integration/test_phase2_python_imports.py`

- [ ] **Step 1: Write the failing test**

```python
# 追加到 tests/integration/test_phase2_python_imports.py
def test_zombie_session_modules_removed():
    """僵尸层退役后仓内不再有 skills._lib.session / session_base / session_manager / session_stats。"""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/integration/test_phase2_python_imports.py -v`
Expected: FAIL（模块仍存在）

- [ ] **Step 3: Write minimal implementation**

删除 4 个模块 + 其单测；同步 import 契约清单、`skills/_lib/README.md` / `INDEX.md` 登记条目、`tools/phase2_path_migrator.py` 历史清单条目。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/integration/test_phase2_python_imports.py -v`
Expected: PASS

- [ ] **Step 5: Defer commit**

### Task 9: 第二份活规范 delta + validate

**Files:**
- Create: `openspec/changes/align-rddf-session-delegate-identity/specs/rddf-session-status/spec.md`
- Modify: `docs/architecture/multi-session.md`（术语表 + backing 指针 + events 不对称声明）
- Modify: `docs/adr/ADR-0010-multi-session-management.md`（Status 注记）
- Test: `openspec validate align-rddf-session-delegate-identity --strict`

- [ ] **Step 1: Write the failing test**

Run: `openspec validate align-rddf-session-delegate-identity --strict`
Expected: FAIL（`rddf-session-status` capability 的 delta 缺失 —— 主 spec 的 GIVEN 仍用旧字段名）

- [ ] **Step 2: Run test to verify it fails**

（同上）

- [ ] **Step 3: Write minimal implementation**

- 按 D3 载体格式产出 `rddf-session-status` 的 `## MODIFIED Requirements`（需求正文替换 + **按场景名**保留既有场景）。
- `multi-session.md`：backing 指针改指 `rddf_session_pkg`；落四类术语表 + events.jsonl 旧字段名的有意不对称声明。
- `ADR-0010`：补 Status 注记（僵尸层退役后其 `SessionCoordinator`/`SessionManager` 部分不再实施）。

- [ ] **Step 4: Run test to verify it passes**

Run: `openspec validate align-rddf-session-delegate-identity --strict`
Expected: `Change 'align-rddf-session-delegate-identity' is valid`

- [ ] **Step 5: Defer commit**

### Task 10: 收口自检（门 + 全量回归）

**Files:**
- Test: `./test.sh --gates`, `./test.sh --full --regression`

- [ ] **Step 1: Write the failing test**

（门禁自检：跑门看红）

- [ ] **Step 2: Run test to verify it fails**

Run: `./test.sh --gates`
Expected: 失败项定位（ruff / mypy / doctor structural / 断言质量 / 隔离门）

- [ ] **Step 3: Write minimal implementation**

修门禁暴露的问题（仅本 change 范围；范围外的历史遗留只记录）。

- [ ] **Step 4: Run test to verify it passes**

Run: `./test.sh --gates` → 再 `./test.sh --full --regression`
Expected: 全绿或仅 `tests/KNOWN_FAILURES.txt` baseline 内失败

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

## 变更历史

| 日期 | 变更 |
|---|---|
| 2026-12-02 | 初版（builder 生成，对齐 ADR-0064 + design.md 护栏 G-1 ~ G-7） |
