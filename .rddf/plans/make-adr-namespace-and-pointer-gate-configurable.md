# make-adr-namespace-and-pointer-gate-configurable Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** `.rddf/project.yaml` 的 `adr.namespaces`（前缀族列表 + digits）驱动编号解析（单一真源 `_lib/adr_namespace.py`），四运行时消费点迁移 + 失明防护 + grandfather 基线只减不增的指针解析闸（`_lib/adr_pointer_gate.py`）+ 跨树 ID 兼容。

**Architecture:** `_lib/adr_namespace.py`（`AdrNamespace` / `load_namespaces` / `canonical_id` / `extract_reference_ids` / `extract_id_from_filename` / `resolve_existing_ids` / `handoff_id` / `canonicalize_id` / `ADR_TOKEN_PROBE` / `has_adr_like_tokens`）；`_lib/adr_pointer_gate.py`（scan surface 默认 = roadmap + `architecture_dir/*.md`，可配 `adr.pointer_scan`/`adr.pointer_exclude`；基线 `.rddf/config/adr-pointer-baseline.json` 三 guard：非空 / 只减不增 / `--write-baseline` 唯一写入口 + 原子写；失明防护）；四消费点（`arch_quality_gate.py` / `arch_audit_check.py` / `adr_index_generator.py` / `write_arch_handoff.py`）引用 resolver。

**Tech Stack:** Python 3.12 stdlib（re/json/os/pathlib/argparse/fnmatch/yaml）、pytest / bats。

---

## File Structure

| File | Responsibility |
|---|---|
| `_lib/adr_namespace.py`（新增） | 命名空间配置 / canonical resolver / 失明探针 / handoff id 归一（单一真源） |
| `_lib/adr_pointer_gate.py`（新增） | 指针解析闸（扫描面/排除类/基线三 guard/失明）+ CLI |
| `_lib/arch_quality_gate.py`（改） | `_discover_existing_adr_ids` / `_extract_adr_refs_in_file` / `_check_arch_alignment`（含失明 + detail message）/ `_collect_cross_tree_notices` 归一 |
| `skills/rdd-doctor/scripts/checks/arch_audit_check.py`（改） | inventory 用 resolver；无族匹配显式措辞（不含 `ADR-0000`） |
| `_lib/adr_index_generator.py`（改） | `scan_adrs` / `check_readme` 用 resolver |
| `skills/rdd-arch/scripts/write_arch_handoff.py`（改） | `_extract_ids` 用 resolver + `handoff_id` |
| `_lib/schemas/config_schema.json`（改） | `adr.namespaces` / `adr.pointer_scan` / `adr.pointer_exclude` |
| `tests/unit/test_adr_namespace.py` / `test_adr_pointer_gate.py` / `test_adr_series_e2e.py`（新增） | AC 可机判 + 判别力 + 三路径系列 fixture |
| `skills/rdd-arch/SKILL.md` / `USAGE.md`（改） | 文档同步（AC-16） |

---

### Task 1: `_lib/adr_namespace.py` — 配置 + canonical resolver + 探针（AC-4 / AC-9 / AC-11 / AC-13 / AC-15）

- [x] **Step 1: Write the failing test** — `test_adr_namespace.py`：缺省 namespace = `ADR-`/4 且 `extract_reference_ids("ADR-0001 x ADR-CEP-0001")` 只出 `{ADR-0001}`（逐字未变）；`adr.namespaces` 多族（`ADR-CEP-`/4 + `ADR-DGPU-`/4）两族均可解析、不互相误报；`{prefix: "ADR-X", digits: 0}` 解析 `ADR-X12`；`extract_id_from_filename` 缺省与系列、ignore_case 行为；`handoff_id` / `canonicalize_id`（`"0001"`↔`ADR-0001`、`CEP-0012`↔`ADR-CEP-0012`）；非法配置（空/坏 YAML/条目缺 prefix/digits 负）⇒ 回退默认 + `problems` 非空；`ADR_TOKEN_PROBE` 命中 `ADR-ZZZ-0001`。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_adr_namespace.py -q`
- [x] **Step 3: Write minimal implementation** — 见 Architecture；`load_namespaces(project_root) -> (list[AdrNamespace], list[str])`。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 2: `_lib/adr_pointer_gate.py` — 指针闸（AC-1 / AC-2 / AC-3 / AC-5 / AC-6 / AC-7 / AC-8 / AC-16）

- [x] **Step 1: Write the failing test** — `test_adr_pointer_gate.py`：系列形态 + 悬空系列引用 `ADR-CEP-0099` ⇒ 未解析 finding（含 file/ref）+ exit 1；失明（配置 `ADR-CEP-`/4，文档 `ADR-ZZZ-0001` ⇒ 解析零引用）⇒ finding 文案含 `失明` + exit 1；无 ADR 类文本 / 空扫描面 ⇒ 不报失明；基线内命中不报红 / 基线外多出必红 / 同文件换新引用文本必红；缺/空基线 + findings ⇒ 失败；无 findings + 无基线 ⇒ 不失败；`--write-baseline`：首次创建允许、之后增长（新 entry ⊄ old）exit 1 字节不变、删项后闸转通过、写入原子（tmp + os.replace，无 tmp 残留）；排除类 glob 命中路径不计入基线/不报红/不触发失明；默认扫描面 = roadmap + `architecture_dir/*.md`；模板 `*-0000-template.md` 不参与。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `check_pointer_gate(project_root, state_root=None) -> PointerGateResult` / `write_pointer_baseline(project_root)` / `PointerBaselineError` / CLI `python3 -m _lib.adr_pointer_gate [--write-baseline] [--project-root R] [--json]`（exit 0/1/2）。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 3: 四消费点迁移（AC-4 / AC-10 / AC-11 / AC-12 / AC-13 / AC-14）

- [x] **Step 1: Write the failing test** — 源码断言：四文件均 import `_lib.adr_namespace` 且不再含 `ADR-(\d{4})` 自造 4 位正则（`ADR_TOKEN_PROBE` 仅在 `adr_namespace.py`）；`arch_audit_check` 无族匹配 ⇒ 摘要不含 `ADR-0000` 且含显式措辞；缺省 `ADR-NNNN` 仓 `latest: ADR-0001` / `ADR-0003` 断言不变；`arch_alignment` 失明（`ADR-ZZZ-0001` + `ADR-CEP-`/4）⇒ 不通过且 `ArchQualityReport.detail["arch_alignment"]["message"]` 含 `失明`；缺省 clean 用例仍通过；`write_arch_handoff` 缺省族 `completed_adr_ids` 仍 `["0001"]`、系列族 `["CEP-0001"]`；`adr_index_generator.check_readme` 缺省仓逐字不变、系列仓 known 集合来自 resolver；`_collect_cross_tree_notices` 旧格式 handoff（`["0001"]`）不新增误报。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — 迁移四处（见 File Structure）：`arch_quality_gate`（含 `ArchQualityReport.detail` message 通道 + `_collect_cross_tree_notices` 归一），`arch_audit_check`，`adr_index_generator`（`scan_adrs` / `check_readme`），`write_arch_handoff`（`_extract_ids` 可选 `namespaces` 参数，默认从 project_root 读）。
- [x] **Step 4: Run test to verify it passes** — `python3 -m pytest tests/unit/test_arch_quality_gate.py tests/unit/test_arch_audit_check.py tests/unit/test_adr_index_generator.py tests/unit/test_adr_index_gate.py tests/unit/test_write_arch_handoff.py tests/unit/test_arch_handoff_fingerprint.py -q`
- [x] **Step 5: Defer commit**

### Task 4: 系列命名端到端 fixture（AC-9 / AC-11 / AC-16）

- [x] **Step 1: Write the failing test** — `test_adr_series_e2e.py`：tmp 项目配置两族（`ADR-CEP-`/4 + `ADR-DGPU-`/4），ADR 文件两族共存 + roadmap 引用两族；三路径同时验证：`ArchQualityReport.verify()` 通过、`arch_audit_check.run` 摘要含 `latest: ADR-...` 且无 `ADR-0000`、`adr_pointer_gate` CLI 通过；再插入一个悬空引用 ⇒ 指针闸 exit 1。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation（如需）**
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 5: 配置 schema 同步（AC-15）

- [x] **Step 1: Write the failing test** — `adr.namespaces` / `adr.pointer_scan` / `adr.pointer_exclude` 在 `config_schema.json` 中校验通过；`adr.namespaces` 非法类型（string / 条目缺 prefix / digits 负）被 schema 拒绝；既有 config 测试绿。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `_lib/schemas/config_schema.json` 的 `adr.properties` 增三键。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 6: 配置文件读取口径与 fallback 告警（AC-15）

- [x] **Step 1: Write the failing test** — 配置缺失/无 `adr.namespaces` ⇒ 静默默认；配置损坏 / 条目非法 ⇒ 默认 + `problems` 非空（`ArchQualityReport.verify()` detail message 或指针闸 findings 显式告警，不静默失明）；`adr.pointer_scan` 显式配置时按 glob 生效。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation**
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 7: 文档同步（AC-16）

- [x] **Step 1: Write the failing test** — `skills/rdd-arch/SKILL.md` 与 `USAGE.md` 含 `adr.namespaces` 与指针闸（`adr-pointer-baseline` / `失明` / `pointer_exclude`）关键片段。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — 两文档增段。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 8: 判别力 + 收口门（AC-16 / 全 AC）

- [x] **Step 1:** 判别力变异记录：将 resolver 临时退回硬编码 4 位（或在测试内 monkeypatch `extract_reference_ids` 为旧 4 位实现）⇒ AC-1 系列用例变红；恢复后全绿（写入 verify 报告）。
- [x] **Step 2:** `./test.sh --gates` 全绿；`./test.sh --quick` 全绿；全量回归 `./test.sh --full --regression` 无新增失败（跑完按需 `git checkout -- _lib/post_flow_wrap.sh`）。
- [x] **Step 3:** 验收报告 `.rddf/reviews/make-adr-namespace-and-pointer-gate-configurable-verify.md` 逐条 AC 工具证据。
- [x] **Step 4: Defer commit**

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1 系列形态悬空引用被指针闸报出 | Task 2 + Task 4 |
| AC-2 失明防护 | Task 2 |
| AC-3 失明负例（无 ADR 文本/空扫描面） | Task 2 |
| AC-4 单一真源断言（四消费点引用 resolver） | Task 1 + Task 3 |
| AC-5 基线只减不增 + 键含引用文本 + 闸不改基线 | Task 2 |
| AC-6 基线 guard（缺/空 + findings ⇒ 失败） | Task 2 |
| AC-7 `--write-baseline` 缩表入口 + 拒绝增长 + 原子写 | Task 2 |
| AC-8 排除类生效（不进基线/不报红/不触发失明） | Task 2 |
| AC-9 多族共存 + `digits=0` | Task 1 + Task 4 |
| AC-10 `arch_audit_check` 无 `ADR-0000` + 缺省断言不变 | Task 3 |
| AC-11 既有 `ADR-NNNN` 仓逐字不变 | Task 1 + Task 3 + Task 4 |
| AC-12 `arch_alignment` 失明防护 + detail message | Task 3 |
| AC-13 canonical ID + 跨树兼容 | Task 1 + Task 3 |
| AC-14 `adr_index_generator` 缺省不变 + 系列用 resolver | Task 3 |
| AC-15 配置非法 fallback + 默认扫描面 + 模板排除 | Task 1 + Task 5 + Task 6 |
| AC-16 判别力 + 文档 + 门 | Task 7 + Task 8 |
