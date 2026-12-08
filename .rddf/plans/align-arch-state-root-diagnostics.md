# align-arch-state-root-diagnostics

**Goal**: 让「跨树覆盖」从静默变成可归因事件：handoff 带 `adr_fingerprint`，`planner_feedback` 的 stale 判定消费它，消费者对「`artifact_root` 不同」或「fingerprint 不同」各产生一条**非阻断** notice（strict 不升级）；并钉死 submodule 的三条实际路径。

**Architecture**: 三处写入/判定 + 一处消费面。(1) `write_arch_handoff.py` 写 `adr_fingerprint = sha256(json({"ids": sorted(set(completed_adr_ids))}))[:16]`（空集稳定）。(2) `_lib/planner_feedback.py`：`computed_from` 增加 `adr_fingerprint`（从 handoff 读，旧 handoff 缺字段 ⇒ `None`），stale 判定加「fingerprint 变化 ⇒ stale」。(3) `_lib/arch_quality_gate.py`：`ArchQualityReport` 增加 `notices: list[str]`（**非 check 通道** ⇒ `strict_wrap` 不升级）；`verify` 比较 `handoff.artifact_root`（归一）与当前 artifact_root、以及 fingerprint 与当前 ADR 集 hash。(4) `_lib/gate.py::_read_arch_handoff_paths(project_root, *, state_root=None)` 双根（关键字默认 ⇒ loop 调用方零改动）。

**Tech Stack**: Python 3.11（`write_arch_handoff` / `planner_feedback` / `arch_quality_gate` / `gate`）、bash（`arch_quality_report.sh` 打印 notices）、pytest、bats。

## 审查记录

**metis**（planner 阶段 1 轮，13 条）：逐条处置见 `.rddf/improvements/align-arch-state-root-diagnostics.md` §metis 结论。关键修正：F2 行号改 `:553-556` 并进 AC；`sessions.json` 实际落 submodule 根（只有 `ledger.jsonl` 走 superproject）；消费点从死代码 `GateMechanism` 移到 `ArchQualityReport` + `_read_arch_handoff_paths`；notice 走非 check 通道；同 ADR 集用 `artifact_root` 补盲。

**Risks / Assumptions**:

- `adr_fingerprint` 只在「ADR 集」上取值 ⇒ 同集不同树必需 `artifact_root` 才能区分（AC-4 明确）。
- 旧 handoff 无 fingerprint ⇒ 一律不报 fingerprint notice（AC-2）。
- submodule 用例是**环境门控**：不可建时 skip，验收报告标「未交付」。
- 不改 `GateMechanism` / `roadmap_migrate.sh`。

---

### Task 1: fingerprint 写入 + stale 消费

**Files:**
- Modify: `skills/rdd-arch/scripts/write_arch_handoff.py`（写 `adr_fingerprint`）
- Modify: `_lib/planner_feedback.py`（`computed_from.adr_fingerprint` + stale 判定）
- Test: `tests/unit/test_arch_handoff_fingerprint.py`（新建）、`tests/unit/test_planner_feedback_*.py`

- [ ] **Step 1: Write the failing test** —— ① fingerprint 确定性：同集不同序同值、重复 id 去重、空集稳定、集变则变；② stale：仅 fingerprint 变（revision 不变）⇒ `stale=true`；② 旧 handoff 无字段 ⇒ stale 退回 revision 比较且不崩。
- [ ] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_arch_handoff_fingerprint.py -q` ⇒ 红（字段不存在）。
- [ ] **Step 3: Write minimal implementation**
  ```python
  # write_arch_handoff.py
  def _adr_fingerprint(ids):
      import hashlib, json
      payload = json.dumps({"ids": sorted(set(ids))}, sort_keys=True, ensure_ascii=False)
      return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
  handoff["adr_fingerprint"] = _adr_fingerprint(completed_adr_ids)
  ```
  `planner_feedback.py`：`_current_adr_fingerprint(state_root)` 读 handoff 的 `adr_fingerprint`（缺 ⇒ None）；`computed_from` 加该键；stale 条件加 `prior_fp and current_fp and prior_fp != current_fp`。
- [ ] **Step 4: Run test to verify it passes** —— 两个 pytest 目标绿 + `python3 -m pytest tests/unit/ -k planner_feedback -q` 不回归。
- [ ] **Step 5: Defer commit**。

### Task 2: 跨树 notice + `_read_arch_handoff_paths` 双根

**Files:**
- Modify: `_lib/arch_quality_gate.py`（`notices` + 比较逻辑）
- Modify: `skills/rdd-arch/scripts/arch_quality_report.sh`（打印 notices，不 fail）
- Modify: `_lib/gate.py`（`_read_arch_handoff_paths(..., *, state_root=None)`）
- Test: `tests/unit/test_arch_quality_gate_dual_root.py`（追加）、`tests/unit/test_gate_arch_handoff_paths.py`（回归）

- [ ] **Step 1: Write the failing test** —— ① 同 ADR 集、`artifact_root` 不同 ⇒ 恰一条 artifact 类 notice、无 fingerprint notice；② ADR 集不同 ⇒ 多一条 fingerprint notice；③ `STRICT_ARCH_GATE=yes` ⇒ `passed` 仍 True、`notices` 非空、`warnings`/`failed_checks` 不含 notice 项；④ `_read_arch_handoff_paths(a, state_root=b)` 从 b 读；单参调用不变。
- [ ] **Step 2: Run test to verify it fails** —— 对应 pytest 红。
- [ ] **Step 3: Write minimal implementation** —— `ArchQualityReport.__init__` 增 `notices: list[str]`；`verify` 计算：
  ```python
  handoff_art = data.get("artifact_root"); own = str(Path(artifact_root).resolve())
  if handoff_art and str(Path(handoff_art).resolve()) != own: report.notices.append(...)
  fp = data.get("adr_fingerprint")
  if fp and fp != _adr_fingerprint(local_ids): report.notices.append(...)
  ```
  ⚠ `notices` **不**进 `warnings`/`failed_checks`；`arch_quality_report.sh` 在 WARN 段后打印 `notices`（前缀 `ℹ️`）。
  `_read_arch_handoff_paths(project_root, *, state_root=None)`：`base = state_root or project_root` 读 handoff；返回路径仍相对 `project_root`。
- [ ] **Step 4: Run test to verify it passes** —— 目标 pytest 绿 + `test_gate_arch_handoff_paths.py` 全绿。
- [ ] **Step 5: Defer commit**。

### Task 3: submodule 三条路径 + planner 读路径 + delta

**Files:**
- Modify: `skills/rdd-planner/SKILL.md`（`:242,251` 改命令）
- Test: `tests/integration/test_arch_submodule_paths.bats`（新建，环境门控）、`tests/integration/test_arch_state_root_alignment.bats`（不回归）

- [ ] **Step 1: Write the failing test** —— ① submodule 内跑 arch ⇒ `.arch-handoff.json` 与 `sessions.json` 在 submodule 根、`ledger.jsonl` 在 superproject；② 无法建 submodule ⇒ skip 且理由写明；③ linked worktree 下 `rddf arch handoff --project-root "$(_resolve_project_root)"` 输出含 canonical 的 `arch_complete_at`。
- [ ] **Step 2: Run test to verify it fails** —— 新 bats 红。
- [ ] **Step 3: Write minimal implementation** —— SKILL.md 两条 prose 改为引用命令（`rddf arch handoff --project-root "$(_resolve_project_root)"`）；其余为测试。
- [ ] **Step 4: Run test to verify it passes** —— 新 bats 绿（或 submodule 用例 skip）+ `./test.sh --gates` + `--quick` + `openspec validate --strict`。
- [ ] **Step 5: Defer commit**。
