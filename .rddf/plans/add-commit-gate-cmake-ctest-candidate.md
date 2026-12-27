# add-commit-gate-cmake-ctest-candidate Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** commit-gate 生成器覆盖 CMake/ctest 形态（`CANDIDATES` 首位，冻结 argv `ctest --test-dir build --output-on-failure`）+ `--timeout-ms` + 顶层键集合 {`verify_commands`, `timeout_ms`} + doctor 面 ⑤（自动推导的非 cmake toolchain 声明 vs 仓内 CMake 测试证据，互斥）+ 文档/CLI 同步。

**Architecture:** 规则单一真源 `_lib/commit_gate_declaration.py`（内容证据 `_cmake_has_test_evidence`：任一 `CMakeLists.txt` 非注释行含 `add_test(`，跳过 `.git`/`build`）；`render_declaration(verify_commands, timeout_ms=None)`；`_lib/cli/commit_gate_cmd.py` 增 `--timeout-ms` 校验与 `cmake -B build` 提示；`skills/rdd-doctor/scripts/checks/commit_gate_check.py` 增面 ⑤。

**Tech Stack:** Python 3.12 stdlib（re/json/pathlib/argparse）、pytest / bats。

---

## File Structure

| File | Responsibility |
|---|---|
| `_lib/commit_gate_declaration.py` | CMake 证据判定 + `CANDIDATES` 首位 cmake + `render_declaration(timeout_ms)` + `detect_unresolved_entries` cmake 分支 |
| `_lib/cli/commit_gate_cmd.py` | `--timeout-ms`（正整数校验 rc=2）+ `_USAGE`/`_print_help` 同步 + ctest 成功提示 `cmake -B build` |
| `skills/rdd-doctor/scripts/checks/commit_gate_check.py` | 面 ⑤ 形态不匹配（互斥 / 最多一条）+ docstring + `fix_hint` 工具链列举 |
| `tests/unit/test_commit_gate_declaration.py` / `tests/unit/test_commit_gate_doctor.py`（既有，增用例） | AC-1..AC-13 可机判断言 + 判别力 |
| `skills/rdd-doctor/SKILL.md` / `skills/rdd-builder/SKILL.md`（或 `USAGE.md`） / `_lib/cli/__init__.py` | 文档与 CLI 摘要同步（AC-11） |

---

### Task 1: CMake 测试证据判定 + `CANDIDATES` 首位 cmake 候选（AC-1 / AC-3 / AC-6 / AC-13）

- [x] **Step 1: Write the failing test** — `derive_verify_commands` 对只含 `CMakeLists.txt`（非注释 `add_test(`）的仓返回精确 `[["ctest", "--test-dir", "build", "--output-on-failure"]]`；混合仓（`pyproject.toml` + pytest 测试件 + 含 `add_test(` 的 `CMakeLists.txt`）同样返回该 ctest argv；注释内的 `add_test(` / 仅 `enable_testing()` / 0 字节 / 非 UTF-8 不可读 ⇒ 不命中 cmake；子目录 `tests/CMakeLists.txt` 含非注释 `add_test(` ⇒ 命中；`.git/` / `build/` 下 `CMakeLists.txt` 不算；既有 pytest/go/cargo 用例全绿。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_commit_gate_declaration.py -q`
- [x] **Step 3: Write minimal implementation**
  - `_cmake_has_test_evidence(root: Path) -> bool`：遍历根及子目录 `CMakeLists.txt`（跳过 `.git` / `build` / `.rddf`），剔除 `#` 注释后 re.search `\badd_test\s*\(`；`OSError`/`UnicodeDecodeError` ⇒ 视为无证据不抛栈。
  - `CANDIDATES` 首位插入 `{"requires": "CMakeLists.txt", "requires_cmake_test": True, "argv": ["ctest", "--test-dir", "build", "--output-on-failure"], "tool": "cmake"}`；`derive_verify_commands` / `detect_unresolved_entries` / `classify_declared_entry` 同源读取（`_candidate_evidence_present` 处理 `requires_cmake_test`；`_has_test_files(root, "cmake")` 委托 `_cmake_has_test_evidence`）。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 2: `detect_unresolved_entries` CMake 分支（AC-2 / AC-10）

- [x] **Step 1: Write the failing test** — 有 `CMakeLists.txt` 但无 `add_test(`（仅 `enable_testing()`）⇒ `detect_unresolved_entries` 含 `ctest --test-dir build --output-on-failure（未找到 cmake 测试件）`；有 `add_test(` ⇒ 不含该提示；`rddf commit-gate init` 对无证据 CMake 仓 rc=3、不写盘、stderr 含手工模板与 ctest 提示（AC-2）。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `detect_unresolved_entries` 增 cmake 分支（`CMakeLists.txt` 存在但 `_cmake_has_test_evidence` 假 ⇒ append 提示）；`_candidate_names` 探测列表按 `requires` 展示（`CMakeLists.txt`）。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 3: `render_declaration(timeout_ms)` + 键集合（AC-4 / AC-7）

- [x] **Step 1: Write the failing test** — `json.loads(render_declaration(cmds))` 顶层键恰为 `{"verify_commands"}`；带 `timeout_ms=300000` 恰为 `{"verify_commands","timeout_ms"}` 且值 300000；无 `version`/`project_type`/`notes`；字节确定（两次同输出）。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `render_declaration(verify_commands, timeout_ms: int | None = None)`（`None` 不写该键；非 None 写）。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 4: CLI `--timeout-ms` 校验 + 提示 + 既有声明交互（AC-4 / AC-9 / AC-12）

- [x] **Step 1: Write the failing test** — `init --timeout-ms 300000` 写盘 `timeout_ms == 300000`；不带参数无该键；非整数 / `0` / 负数 / 缺值 ⇒ rc=2 不写盘；`init` 在 CMake-only 仓写出可解析声明（端到端）且 stdout 含 `cmake -B build`；声明已存在未 `--force`（即使带 `--timeout-ms`）⇒ rc=0 不覆盖；`--force` 沿用既有合法声明 ⇒ 不写盘（现状不变）。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — 解析 `--timeout-ms <N>` / `--timeout-ms=<N>`（值型参数校验：`int` 且 > 0；非法打印 `❌` + `_USAGE` 到 stderr，返回 2，在任何写盘之前）；`_USAGE` 与 `_print_help` 更新（含 ctest / `--timeout-ms`）；生成 ctest 声明时 stdout 追加 `cmake -B build` 提示行。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 5: doctor 面 ⑤ 形态不匹配（AC-5 / AC-8）

- [x] **Step 1: Write the failing test** — 仓有 CMake 测试证据 + 声明仅 `[["python3","-m","pytest"]]`（tracked）⇒ 1 条 WARNING 具名 `.rddf/commit-gate.json`、`fix_hint` 含 `ctest --test-dir build --output-on-failure` 与 `cmake -B build`；声明为显式 argv（`["python3","-m","pytest","test/python/"]`）或已含 `ctest` 命令 ⇒ 不报；前四面（未声明/空壳/未 tracked/裸入口）优先级与互斥保持（每 category 最多 1 条 finding）。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `commit_gate_check.run` 在面 ④ 之后增面 ⑤：`_cmake_has_test_evidence(root)` 且 声明的所有命令 `classify_declared_entry == "toolchain"` 且 无 argv[0]=="ctest" 的命令 ⇒ 返回一条 WARNING；docstring 改为五面；`fix_hint` 工具链列举补 cmake/ctest。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 6: 文档 / CLI 摘要同步（AC-11）

- [x] **Step 1: Write the failing test** — 断言 `_print_help()` 输出含 `ctest` 与 `--timeout-ms`；`skills/rdd-doctor/SKILL.md` 的 commit-gate 段含面 ④ 与面 ⑤ 描述（不再只写三面）；`skills/rdd-builder/SKILL.md` 或 `USAGE.md` 的 commit-gate 段提及 ctest。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — 更新 `_print_help` / `_USAGE` / `_lib/cli/__init__.py` 摘要行；`skills/rdd-doctor/SKILL.md` 补四面→五面；`skills/rdd-builder/SKILL.md`（或 `USAGE.md` 实际存在者）commit-gate 段补「CMake/ctest 形态」。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 7: 判别力 + 边界收口（AC-3 / AC-13）

- [x] **Step 1:** 记录变异测试：临时从 `CANDIDATES` 移除 cmake 候选 ⇒ AC-1 用例变红；恢复后全绿（写入 verify 报告）。
- [x] **Step 2:** 复核边界用例齐备：注释 `# add_test(` / 仅 `enable_testing()` / 0 字节 / 非 UTF-8 / 子目录 `CMakeLists.txt` / `.git`·`build` 忽略 / `--timeout-ms=0` 与负值。
- [x] **Step 3:** `python3 -m pytest tests/unit/test_commit_gate_declaration.py tests/unit/test_commit_gate_doctor.py -q` 全绿。
- [x] **Step 4: Defer commit**

### Task 8: 收口门（AC-6 / AC-14）

- [x] **Step 1:** `./test.sh --gates` 全绿。
- [x] **Step 2:** `./test.sh --quick` 全绿；全量回归 `./test.sh --full --regression` 无新增失败（跑完按需 `git checkout -- _lib/post_flow_wrap.sh`）。
- [x] **Step 3:** 验收报告 `.rddf/reviews/add-commit-gate-cmake-ctest-candidate-verify.md` 逐条 AC 工具证据。
- [x] **Step 4: Defer commit**

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1 精确 ctest argv + 混合仓 | Task 1 |
| AC-2 无证据 CMake 仓 rc=3 + 模板 + 提示 | Task 2 |
| AC-3 判别力（精确断言 + 变异记录） | Task 1 + Task 7 |
| AC-4 `--timeout-ms` 写入 / 缺省无键 / 非法 rc=2 | Task 3 + Task 4 |
| AC-5 doctor 面 ⑤ + 互斥 + 不误报 | Task 5 |
| AC-6 既有 pytest/go/cargo 回归全绿 | Task 1 + Task 8 |
| AC-7 顶层键集合断言 | Task 3 |
| AC-8 面 ⑤ 文案建议命令 + `cmake -B build` 提示 | Task 5 |
| AC-9 init 成功输出含 `cmake -B build` | Task 4 |
| AC-10 `detect_unresolved_entries` cmake 提示 | Task 2 |
| AC-11 文档/CLI 同步可机判 | Task 6 |
| AC-12 既有声明交互不变 | Task 4 |
| AC-13 边界（注释/非 UTF-8/子目录/忽略目录） | Task 1 + Task 7 |
| AC-14 端到端 + 门（pytest/--gates/全量回归） | Task 4 + Task 8 |
