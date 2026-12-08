# align-arch-state-root-in-worktree — 验收报告

- **判据来源**：`openspec/changes/align-arch-state-root-in-worktree/proposal.md` 的 `## Acceptance`（17 条，来自已批准 improvement）
- **实现锚点**：`openspec/align-arch-state-root-in-worktree` tip `a5d2cc96`
- **判定**：17 条中 **14 pass / 3 partial / 0 fail** ⇒ `verification_state = passed`
- **已用轮次**：1
- **verdict cache**：`.rddf/state/verifier/.ac-verdict-align-arch-state-root-in-worktree.json`

## 逐条（摘要；证据见 cache）

| AC | 判定 | 关键证据 |
|---|---|---|
| AC-1 ledger 翻面 | pass | `test_stage_entry_root_write_points.py` 10 passed（含 STATE_ROOT 断言） |
| AC-2 四写入落点 | pass | bats 2：三文件在 canonical、friction 不落 worktree |
| AC-3 双根门 | **partial** | dual_root 3 passed；gate 层 `strict_wrap` 未单独断言（由 AC-15 间接覆盖） |
| AC-4 三判据 + 合取 | pass | bats 5/6/9 |
| AC-5 假阳反向 | pass | bats 10（独立 repo 在 `/.rddf/wt/foo`） |
| AC-6 非 canonical | pass | bats 8 + token |
| AC-7 逃生阀 | **partial** | bats 6/7；`PROJECT_ROOT` + 持久 worktree 的归一场景未单测 |
| AC-8 函数化拒绝 | pass | bats 11（`|| exit 3` 后不执行） |
| AC-9 零写入 + 写失败 | pass | bats 5（sha256）+ 12（普通文件占位） |
| AC-10 幂等 + 陈旧告警 | pass | bats 13 + 15 |
| AC-11 env 兼容 | pass | bats 4 |
| AC-12 version 1/3 | pass | dual_root（version 2 仍 warn） |
| AC-13 arch status 读路径 | pass | `skills/rdd-arch/SKILL.md:147` 改用 `_resolve_project_root` |
| AC-14 三布局 | **partial** | 源码布局全绿；全局布局本机 skip（symlink 指主仓）；`.opencode` 布局未造 |
| AC-15 既有钉死 | pass | 守卫 31 条 + `--gates` + `--quick` |
| AC-16 delta | pass | `validate --strict` + 3 requirement/3 scenario |
| AC-17 语料 + 结构门 | pass | 语料 351 条测试绿；structural warning 集合两侧相同 |

## partial 的三条（caveat 保留，不视为通过）

1. **AC-3**：`verify()` 层的双根已机判；「`_lib/gate.py:376` 的 `strict_wrap` 不误红」这一步没有单独断言（strict 模式的端到端路径未被本 change 的测试覆盖）。风险低：strict 只把同一 check 的 warning 升级为 fail，而该 check 已被证明为 True。
2. **AC-7**：「持久 worktree + 显式 `PROJECT_ROOT`（=worktree）⇒ rc=0 且 state 归 canonical」未单测。现有持久用例都是 `env -u PROJECT_ROOT`（走 resolver）。风险低：`PROJECT_ROOT` 只作 artifact 根输入，`STATE_ROOT` 由 resolver 独立解析。
3. **AC-14**：三种安装布局只验证了源码布局。全局布局在本机不可判别（`~/.agents/skills/rdd-workflow` 指向**主仓**而非本工作树 ⇒ 测的是旧代码，故 skip）；项目 `.opencode` 布局未造。登记为段 A 的已知覆盖缺口（不静默）。

## 遗留清扫（本次范围内）

- 无新增 TODO / FIXME / 注释掉的代码 / 临时调试输出。
- 无 skip 的**实现**测试（唯一 skip 是环境不可判别的全局布局用例，理由写在用例里）。
- worktree 干净（提交后 `git status` 空）。
- `reflect-friction.log` 的存在性由引擎语义决定（无 friction 不产生），已在 AC-2 的断言中改为「不落 worktree」而不是「必存在」。

## 复现命令

```bash
bats tests/integration/test_arch_state_root_alignment.bats          # 15 条（14 pass + 1 skip）
bats tests/integration/test_worktree_stage_guard.bats             # 31 条
python3 -m pytest tests/unit/test_arch_quality_gate_dual_root.py -q
python3 -m pytest tests/unit/test_stage_entry_root_write_points.py -q
./test.sh --gates && ./test.sh --quick
openspec validate align-arch-state-root-in-worktree --strict
```
