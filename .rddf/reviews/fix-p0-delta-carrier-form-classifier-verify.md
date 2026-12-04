# 验收报告 — fix-p0-delta-carrier-form-classifier

- **change**: `fix-p0-delta-carrier-form-classifier`（源 improvement 同名，1:1 主 change）
- **决策真源**: improvement `fix-p0-delta-carrier-form-classifier`（P2；P0 走 `--from-improvement` 通道）
- **实现分支 tip（判决锚点）**: `93addafa80e1`（`openspec/fix-p0-delta-carrier-form-classifier`）
- **验收路径**: **`rdd-verifier` skill 产品主路径**（v2.0 内联 LLM Verification Protocol）
  —— 分流三条件本次全部满足（`## Acceptance` 段在 / `in_worktree` 且 5/5 / skill 可加载）
- **判决缓存**: `.rddf/state/verifier/.ac-verdict-fix-p0-delta-carrier-form-classifier.json`
  （schema v2，`codebase_commit` = **实现分支 tip**；`verification_state=passed`，`failed_acs=[]`）
- **loop 状态**: `.rddf/state/verifier/fix-p0-delta-carrier-form-classifier.json`
  → `route=archive-ready`、`loop_count=0`
- **已用轮次**: 1 轮（6 pass / 0 partial / 0 fail），无打回
- **无活规范 delta**: 本 change 改的是**契约的判定方式**，不是契约本身 ⇒ 活规范无需变更
  ⇒ `.openspec.yaml` 标 `skip_specs: true`

---

## 1. 判据来源

`openspec/changes/fix-p0-delta-carrier-form-classifier/proposal.md` 的 `## Acceptance` 段
= **6 条**（AC-1 … AC-6），由 improvement 的同名段逐字生成（头部机读字段齐备）。

## 2. 逐条判定（6 条，每条 ≥1 工具证据；证据均在**合并后的 master** 上重跑）

| AC | 判定 | 证据（合并后 master 实测） |
|---|---|---|
| AC-1 判别力（先红后绿）：显式「无 delta」⇒ P0 exit 0 + 产出 proposal.md + 不产 delta 载体 | **pass** 0.95 | `test_p0_delta_carrier_form.bats` 2/2；AC-1 用例：fixture 带 `**delta**: 无（恢复既有契约的可达性）` 且无 `**语义要求**` ⇒ P0 退出码 0、输出不含「缺少 **语义要求**」、`proposal.md` 已产出、`specs/` 下**无任何 `spec.md`**。实现落点：`generate_spec_delta` 改为「先分类 → 再判是否请求 delta → 最后才要求 `**语义要求**`」 |
| AC-2 错误信息指真病因：非法取值 ⇒ 报错指名该字段 + 合法取值清单，**不得**报「缺少语义要求」 | **pass** 0.95 | 同 bats AC-2 ok：退出码非 0、输出含 `delta`、含 `added`、**不含**「缺少 **语义要求**」；`test_generate_full_proposal_delta.py` 直接断言错误串含 `delta`/`added`/`modified` 且不含「语义要求」 |
| AC-3 合法形态不回归（`added`/`modified` 逐值不变；缺省仍 `DeltaNotRequested`） | **pass** 0.95 | `test_generate_full_proposal_delta.py` + `test_delta_carrier.py` + `test_generate_full_proposal_corpus.py` 共 16 passed（含「真的请求 delta 却缺语义要求 ⇒ 仍报原错」「缺省 ⇒ DeltaNotRequested」）；既有 `test_rdd_builder_phase0_source_resolution.bats` + `test_rdd_builder_phase0_missing_source.bats` **22/22**；实现：`is_modified = (delta_kind == 'modified')`（分类器判定），MODIFIED/ADDED 分块逻辑未改 |
| AC-4 5 份草稿的取值都被判为合法形态（机械断言） | **pass** 0.9 | 逐份读 5 份目标 improvement 的取值并调 `classify_delta_field` ⇒ **全部判为 `none`**（合法）；全语料扫描（344 份）⇒ **0 非法**（323 缺省 + 16 合法 + 5 显式无 delta）；`test_doctor_improvement_delta_carrier.py` 3/3（含 4 类合法取值 ⇒ 零 finding） |
| AC-5 形态门防复发：已接进质量门 + 注入非法取值 ⇒ **门红** | **pass** 0.95 | **注入验证**（临时目录，不碰真仓）：`RDDF_PROJECT_ROOT=<tmp> doctor.sh --category improvement-delta-carrier` ⇒ `=== CRITICAL (1) ===` + 指名 `.rddf/improvements/injected-bad.md` + 非法取值 + 合法取值清单 + Fix 提示、**rc=2**（⇒ structural 阻塞门红）；接线落点：`doctor_main.py` 的 `_CHECKERS` 已注册 + `_GATES['structural']['categories']` 已列入（真正在 `--gates` 里执行）；真实仓：✅ All 1 categories OK |
| AC-6 门绿 + 回归无新增失败 | **pass** 0.95 | `./test.sh --gates` ✅ ALL PASSED（openspec validate 173 passed / 0 failed）；`report_regression.sh` 评估 **249/249**、已知失败 4、**新增失败 0**；pytest unit 3956 passed / 3 skipped、integration 201 passed |

## 3. 失败项与路由建议

无。`failed_acs = []`、`loop_count = 0`、`route = archive-ready` ⇒ 不打回 builder / planner。

## 4. 遗留清扫

| 项 | 结果 |
|---|---|
| TODO / FIXME / 半截实现 | 无（本次改动的 12 个文件内 `TODO\|FIXME\|XXX\|HACK` 命中 0） |
| 临时调试日志 | 无（新增输出只有面向用户的形态说明文案；分类器无输出） |
| 被 skip 的测试 | 无新增 skip；pytest unit 的 3 个 skip 是既有条件跳过（`REPO_ROOT not set` / 无 active change 的 `specs/` / package init） |
| 未替换的 mock | 无（4 个新测试文件全部用真实临时目录 / 真实脚本） |
| 临时代码 / fallback 分支 | 分类器是**唯一**新增分支（5 个分类，无 fallback）；分类器**永不抛** |
| 注释掉的代码块 | 无 |
| **实施期偏离**（3 条，已逐条写入 plan 的偏离声明） | **D-1** plan 漏了「登记 doctor 新类别 ⇒ 同步 SKILL.md usage 行 + 检查概览表」这条既有强制义务（回归门报 3 条新增失败）⇒ **改的是文档，不是门**；**D-2** plan 的 bats fixture 太薄（0 条 AC）⇒ 先被 ADR-0065 的 fail-loud 挡住，根因不是被测对象 ⇒ 补全 5 段 + 2 条 checkbox；**D-3** AC-1 的断言口径修正为「未产出 delta 文件」而非「空目录不存在」（空目录是已登记的 L4 半成品缺陷，本稿 Out Scope 明确不动） |
| 范围边界 | 未动 L4（空 `specs/` 半成品）；未动 delta 的生成语义；未给「不需要 delta」的 change 硬造 `**语义要求**` |
| 语料 golden snapshot | 本 change 未改任何 improvement 文本 ⇒ 快照无需刷新（344 份不变） |

## 5. 归档执行记录

| 步 | 动作 | 观测 |
|---|---|---|
| 1 | `sync_worktree_artifacts`（worktree → 主仓） | 无冲突，rc=0；主仓 `tasks.md` 5/5 |
| 2 | P2.5 派发（用户裁决 **merge**） | 显示 `tasks 5/5（已完成）` |
| 3 | `record_tasks_snapshot` | `tasks_done=5 / tasks_total=5` |
| 4 | 合并前处置：备份 plan 文件（`/tmp/opencode/plan-synced-c3.md`）+ `git checkout HEAD --` 复位（git 拒绝覆盖已跟踪的本地修改） | 内容未丢 |
| 5 | `git merge --no-ff openspec/fix-p0-delta-carrier-form-classifier` | `09f2ae19`（12 文件） |
| 6 | `rddf rdd-verify`（批量） | `1 change(s) in queue` → `aggregate exit 0 (states: ['passed'])` |

## 6. 复现命令

```bash
bats tests/integration/test_p0_delta_carrier_form.bats   # 2/2
python3 -m pytest tests/unit/test_delta_carrier.py tests/unit/test_generate_full_proposal_delta.py tests/unit/test_doctor_improvement_delta_carrier.py -q   # 12/12
RDDF_PROJECT_ROOT=<tmp> bash skills/rdd-doctor/scripts/doctor.sh --category improvement-delta-carrier   # 注入非法取值 ⇒ rc=2（CRITICAL）
rddf rdd-verify                                            # exit 0, states: ['passed']
./test.sh --gates                                          # ALL PASSED
bash tests/scripts/report_regression.sh                    # 249/249，新增失败 0
```
