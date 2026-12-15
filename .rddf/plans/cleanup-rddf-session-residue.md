# cleanup-rddf-session-residue Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 收敛四处会话残留：① 删 `orchestrate_cmd._get_session_id` 的 `current` 死分支；② 删零调用方的 `rddf_sessions_gc.py` 及其 bats；③ 删 schema 的 `metrics` 属性（无生产者）并同步守卫/测试；④ 按 ADR-0064 增补 B（V-13）统一 sessions 版本谱系叙述；⑤ 把 `add-delegate-session-leak-visibility` 登记到独立载体。

**Architecture:** 纯清理 + 文档对齐，无数据迁移、无公开 API 签名变更。④ 的逐字判据串以 `sessions_schema.json` 的 `properties.version.description` 为唯一真源；顶层 `version.const` 回退 `"v1"`（schema 元数据基线）。

**Tech Stack:** Python（`_lib/cli/orchestrate_cmd.py`）、JSON Schema（`_lib/schemas/sessions_schema.json`）、Markdown（SKILL.md / docs/schemas/README.md / CHANGELOG.md）、pytest + bats。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/cli/orchestrate_cmd.py` | 删 `current` 死分支（`_get_session_id` 只留 env → UUID） |
| `skills/rddf-session/scripts/rddf_sessions_gc.py` | 删除（零生产调用方） |
| `_lib/schemas/sessions_schema.json` | 删 `metrics` 属性；顶层 `version.const` → `"v1"` + description 指向能力谱系 |
| `skills/rddf-session/SKILL.md` | `:306` 的 schema 版本表述指向能力谱系串 + 注明 const=v1 |
| `docs/schemas/README.md` | `:7` / `:124` 的 bump 口径 + sessions 行 Version 列 |
| `CHANGELOG.md` | 记录删除已分发脚本（spoke 提示） |
| `.rddf/improvement-suggestions.md` | 登记 `add-delegate-session-leak-visibility`（独立入库载体） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_orchestrate_cmd.py` | 锁「env → UUID」回落不变（+ sessions.json `current` 键不再被读取） |
| `tests/integration/test_rddf_sessions_gc.bats` | 删除（与脚本同批） |
| `tests/unit/test_session_metrics.py` | const 断言 → `v1`；删 metrics 存在性断言 |
| `tests/unit/test_no_stale_dup_layer.py` | 去掉「`metrics` 必须存在」守卫 |

---

### Task 1: ① 删 `current` 死分支 + 回落断言（AC-1）

**Files:**
- Modify: `_lib/cli/orchestrate_cmd.py:118-131`
- Test: `tests/unit/test_orchestrate_cmd.py`

- [x] **Step 1: 写判别性测试** — 在 `tests/unit/test_orchestrate_cmd.py` 增一条：sessions.json 含 `{"current": {"execution_session_id": "ses_dead"}}` 且 env 未设 ⇒ 仍返回 UUID（不返回 `ses_dead`）；env 存在 ⇒ 用 env（既有 `test_get_session_id_reads_from_env`）。
- [x] **Step 2: 跑测试确认红** — `python3 -m pytest tests/unit/test_orchestrate_cmd.py -q`（新用例应失败，因为当前还会读 `current`）。
- [x] **Step 3: 删死分支** — `_get_session_id` 改为只做 `os.environ.get("RDDF_OPENCODE_SESSION_ID", uuid.uuid4().hex)`；更新 docstring（不再说「try sessions.json first」）；清理不再用的 import（若 `json` / `Path` 在文件他处仍用则保留）。
- [x] **Step 4: 跑测试确认绿** — 同命令全绿；`grep -n '"current"' _lib/cli/orchestrate_cmd.py` 为 0 命中。
- [x] **Step 5: Defer commit**。

### Task 2: ② 删零调用方 gc 脚本 + 其 bats（AC-2）

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_sessions_gc.py`
- Test: `tests/integration/test_rddf_sessions_gc.bats`

- [x] **Step 1: 删脚本** — `git rm skills/rddf-session/scripts/rddf_sessions_gc.py`。
- [x] **Step 2: 同批删 bats** — `git rm tests/integration/test_rddf_sessions_gc.bats`（4 case 全以「脚本存在」为前提）。
- [x] **Step 3: 验收 grep** — `grep -rn rddf_sessions_gc . --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=__pycache__` 只剩 `.rddf/**` 历史记录（白名单）。
- [x] **Step 4: 回归** — `bats tests/integration/test_global_install_external_project.bats` 绿。
- [x] **Step 5: Defer commit**。

### Task 3: ③ 删 `metrics` 属性 + 两处守卫/测试同步（AC-3 默认出口）

**Files:**
- Modify: `_lib/schemas/sessions_schema.json:87-96`
- Test: `tests/unit/test_session_metrics.py`
- Test: `tests/unit/test_no_stale_dup_layer.py:148`

- [x] **Step 1: 删属性** — 从 `$defs.Session.properties` 删 `metrics` 块（`additionalProperties: false` 保留 ⇒ 带 metrics 的记录本就非法）。
- [x] **Step 2: 更新守卫** — `tests/unit/test_no_stale_dup_layer.py` 去掉 `assert "metrics" in session_props`（改断言 `metrics` 不在 `session_props`，或在 docstring 说明该守卫随 AC-3 出口退役）。
- [x] **Step 3: 更新 metrics 测试** — `tests/unit/test_session_metrics.py`：删「metrics 存在/子字段/最小载荷」三条，保留 v2 兼容断言（把它改名为 defs 兼容检查亦可），并把 `test_schema_version_is_v3` 改为断言 `const == "v1"`（Task 4 会一并落）。
- [x] **Step 4: 跑测试** — `python3 -m pytest tests/unit/test_session_metrics.py tests/unit/test_no_stale_dup_layer.py -q` 全绿；`grep -n '"metrics"' _lib/schemas/sessions_schema.json` 为 0。
- [x] **Step 5: Defer commit**。

### Task 4: ④ 版本谱系对齐 ADR-0064 增补 B / V-13（AC-4）

**Files:**
- Modify: `_lib/schemas/sessions_schema.json:3-20`
- Modify: `skills/rddf-session/SKILL.md:306`
- Modify: `docs/schemas/README.md:7,124,69`
- Test: `tests/unit/test_session_metrics.py`

- [x] **Step 1: schema 顶层 version** — `version.const` = `"v1"`；顶层 `version.description` = 「schema metadata baseline per `fix-schema-version-field`（恒 v1）；能力谱系见 `properties.version.description`」；`properties.version.description` 保持 ADR 的逐字判据串不动。
- [x] **Step 2: SKILL.md** — `:306` 改为指向能力谱系串（`properties.version.description` 为真源）+ 注明元数据 `const=v1`。
- [x] **Step 3: docs/schemas/README.md** — `:7` / `:124` 改为「改载荷结构时更新 `properties.version.description` 的能力谱系（载荷 `version` 恒 1）；顶层 `version.const` 是 schema 元数据基线，恒 v1，不随能力演进 bump」；「Version」列 sessions 行改为 `v1–v4（能力谱系；载荷恒 1）`。
- [x] **Step 4: 测试 const 断言** — `tests/unit/test_session_metrics.py` 断言 `const == "v1"`（并更名为 `test_schema_version_const_is_v1`）。
- [x] **Step 5: 回归断言** — `grep -n "版本声明修订" docs/adr/ADR-0040-session-metrics.md docs/adr/ADR-0055-guide-orchestrator-session-event-bus.md` 两处仍在。
- [x] **Step 6: Defer commit**。

### Task 5: ⑤ 挂点登记 + 全量门（AC-5 / AC-6）

**Files:**
- Modify: `.rddf/improvement-suggestions.md`
- Modify: `CHANGELOG.md`

- [x] **Step 1: 登记挂点** — `improvement-suggestions.md` 增一行 `add-delegate-session-leak-visibility`（P3，来源写明 cleanup-rddf-session-residue Out Scope），满足 AC-5 判据（`grep -rln ... .rddf/ | grep -v cleanup-rddf-session-residue.md` 非空）。
- [x] **Step 2: CHANGELOG** — `## [Unreleased]` 加一条，记脚本删除 + spoke 迁移提示。
- [x] **Step 3: gates** — `./test.sh --gates` 全绿。
- [x] **Step 4: quick** — `./test.sh --quick` 全绿。
- [x] **Step 5: doctor** — `rddf doctor --category state` / `--category layout` 绿；`bash tests/scripts/report_regression.sh` 无新增失败。
- [x] **Step 6: Defer commit**。
