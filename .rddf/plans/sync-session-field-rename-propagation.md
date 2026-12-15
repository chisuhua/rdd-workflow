# sync-session-field-rename-propagation Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 落实 ADR-0064 增补 A：state_vector 侧保留字段名但**语义正名**（执行体）；两处活文档改述；产出 spoke 可发现的迁移说明 + 影响面清单。

**Architecture:** 四个落点 = ① `_lib/schemas/state_vector_schema.json` 的字段 description；② `docs/architecture/multi-session.md` 术语条目；③ `skills/rdd-env-bootstrap/SKILL.md` + `skills/rddf-session/scripts/rddf_session.py` docstring 的旧表述；④ 新增 `docs/migration/session-identity-field-rename.md`（含影响面五类清单 + 自检命令）+ `docs/migration/v3-to-v4.md` 指针。**不改**任何公开参数名 / 字段名 / 数据。

**Tech Stack:** Markdown + JSON schema description；pytest（判定用）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/schemas/state_vector_schema.json` | `owner_opencode_session_id` description 写「执行体」语义 + 保留字段名 + 指向 ADR-0064 增补 A |
| `docs/architecture/multi-session.md` | 术语/不对称段新增该字段条目 |
| `skills/rdd-env-bootstrap/SKILL.md` | 旧表述改述（不改正名） |
| `skills/rddf-session/scripts/rddf_session.py` | 模块 docstring 旧表述改述（不改正名） |
| `docs/migration/session-identity-field-rename.md`（新） | 字段正名 + 读时归一化契约 + spoke 升级注意 + 影响面五类清单 + 自检命令 |
| `docs/migration/v3-to-v4.md` | 指向新迁移说明的链接 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_session_identity_migration_doc.py`（新） | AC-1 五类清单完备且互斥 / AC-3 description 语义 / AC-5 旧表述零命中 / AC-6 公开参数名仍在 / AC-7 迁移文档与指针 + md links 绿 |

---

### Task 1: 判据测试

- [x] **Step 1: Write the failing test** — 新建 `tests/unit/test_session_identity_migration_doc.py`：① 影响面五类清单：每个命中路径恰落一类（互斥 + 完备，普查范围排除本次 change 工件与本文件）；② `state_vector_schema.json` 的 description 含「执行体」且含字段名；③ 全仓 `bind to a rddf-session via \`owner_opencode_session_id\`` 0 命中；④ `skills/rddf-session/scripts/rddf_session.py` 的公开参数名行仍在；⑤ 迁移说明存在 + `docs/migration/v3-to-v4.md` 含指针 + `check_md_links.py --all` 绿。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_session_identity_migration_doc.py -q` ⇒ 红。
- [x] **Step 3: Write minimal implementation** — 上述六个落点（schema description / multi-session 术语 / 两处旧表述 / 迁移说明 + 指针）。
- [x] **Step 4: Run test to verify it passes** — 同命令全绿。
- [x] **Step 5: Defer commit**。

### Task 2: 回归 + 判别力

- [x] **Step 1: 判别力** — 临时还原 `rdd-env-bootstrap/SKILL.md` 的旧表述 ⇒ AC-5 用例红；恢复。
- [x] **Step 2: 回归** — `python3 -m pytest tests/unit/ -q`、`./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
