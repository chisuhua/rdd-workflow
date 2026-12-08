# align-arch-state-root-diagnostics — 验收报告

- **判据来源**：`openspec/changes/align-arch-state-root-diagnostics/proposal.md` 的 `## Acceptance`（9 条，来自已批准 improvement）
- **实现锚点**：`openspec/align-arch-state-root-diagnostics` tip `6697c758`
- **判定**：9/9 pass，0 fail，0 partial ⇒ `verification_state = passed`
- **已用轮次**：1
- **verdict cache**：`.rddf/state/verifier/.ac-verdict-align-arch-state-root-diagnostics.json`

## 逐条判定

| AC | 判定 | 关键证据 |
|---|---|---|
| AC-1 fingerprint 写入与确定性 | pass | 先红（`ImportError: adr_fingerprint`）→ 绿；5 条单测覆盖同集异序 / 重复 id / 空集 / 集变 |
| AC-2 向后兼容 | pass | 旧 handoff 无字段 ⇒ 不报指纹 notice（dual_root）、stale 退回 revision（fingerprint 测试） |
| AC-3 stale 消费 fingerprint | pass | 仅指纹变（revision 不变）⇒ stale；用 `recompute_planner_feedback` 落盘后再比对 |
| AC-4 跨树 notice · strict 不升级 | pass | 同集跨树恰一条 artifact notice；`STRICT_ARCH_GATE=yes` 下 `passed=True`；端到端脚本打印 ℹ️ 且退出 0 |
| AC-5 fingerprint notice | pass | ADR 集不同 ⇒ 第二条 notice；端到端输出含 `handoff.adr_fingerprint=6ad1b9fa… != this tree=45b716d0…` |
| AC-6 `_read_arch_handoff_paths` 双根 | pass | 新增用例 art/state 两树分别命中；`--quick` 全绿证明单参调用零改动 |
| AC-7 submodule 三条实际路径 | pass | bats 4/4 真跑（本机未 skip）：handoff + sessions.json 在 submodule 根，ledger 解析根 = superproject |
| AC-8 planner 读路径 | pass | 默认 `--project-root .` 读空；resolver 形式读到 canonical（同一条 bats 两半） |
| AC-9 段 A 回归 + delta + 语料 + 结构门 | pass | 15 / 4 / 31 bats 全绿；`--gates` + `--quick`；`validate --strict`；structural 两侧逐行相同 |

## 设计要点（与草案对齐）

1. **fingerprint 定义单点**：`_lib/arch_fingerprint.py`。writer 懒引入（模块仍只依赖 stdlib），gate 侧同样用它 ⇒ 不会出现「两处算法漂移」。
2. **notices 是非 check 通道**：不进 `warnings` / `failed_checks` ⇒ `strict_wrap` 无从升级。这是 metis 第 4 条的直接结果。
3. **同集盲区由 `artifact_root` 覆盖**：fingerprint 只能看出 ADR 集漂移；同分支多 worktree 共享 `docs/adr` ⇒ 指纹相同，靠段 A 已写的 `artifact_root` 归因。
4. **submodule 不是「统一」而是「钉死实际落点」**：handoff / sessions.json 落 submodule 自身根（`--show-toplevel`），ledger 落 superproject（`_rddf_resolve_state_root`）。ADR-0066 D4 的原始表述「sessions.json 落 superproject」在代码上不成立，本报告按实际路径认定。

## 已知边界（不隐瞒）

- **loop 调用方仍单根**：`_lib/loop/actions.py:350` / `_lib/loop/detectors.py:184` 仍只传 `project_root`。`state_root` 关键字是给「手里有 canonical 根」的调用方用的；这两个调用点没有该信息，本 change 不改（scope 收在 AC-6 的「单参零改动」）。
- **submodule 用例依赖本机 git 允许 file:// submodule**：`protocol.file.allow=always` 显式放开，失败则 skip 且打印原因；本次未触发 skip。
- **fingerprint 不含 `adr_dir` / `adr_pattern`**：同 id 集、不同目录视为同值（按设计）。路径漂移由 `artifact_root` 报。

## 遗留清扫（本次范围内）

- 无新增 TODO / FIXME / 注释掉的代码 / 临时调试输出。
- 无 skip 的实现测试（submodule 用例本次真跑；skip 门只在环境不允许时触发）。
- worktree 提交后 `git status` 空（`.rddf/plans/*` 已随 Task 1 提交，归档时清理）。
- `roadmap_migrate.sh` 未动（按裁决只引用 ADR 登记）；`GateMechanism` 未动（死代码，不为其加双根）。

## 复现命令

```bash
python3 -m pytest tests/unit/test_arch_handoff_fingerprint.py -q
python3 -m pytest tests/unit/test_arch_quality_gate_dual_root.py tests/unit/test_gate_arch_handoff_paths.py -q
bats tests/integration/test_arch_submodule_paths.bats
bats tests/integration/test_arch_state_root_alignment.bats
bats tests/integration/test_worktree_stage_guard.bats
./test.sh --gates && ./test.sh --quick
openspec validate align-arch-state-root-diagnostics --strict
```
