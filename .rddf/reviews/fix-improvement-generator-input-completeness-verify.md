# fix-improvement-generator-input-completeness — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/fix-improvement-generator-input-completeness` 的 tip
> `a888fa22860d1b7e00bcfdc9111e60928edcafa5`（已合入 master）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-fix-improvement-generator-input-completeness.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`、`ac_fingerprint: 5429504c…`）
> 共享审计 `.rddf/state/verifier/.ac-verification.jsonl` 已追加 1 行。

## 一、判据来源

- 优先级 2：`openspec/changes/fix-improvement-generator-input-completeness/proposal.md` 的
  `## Acceptance` 14 条（与 `.rddf/improvements/fix-improvement-generator-input-completeness.md` 一致）。
- 优先级 1（用户口头）：自主推进直到归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 缺段 ⇒ `MissingGeneratorInputError`（ValueError 子类）+ CLI exit 1 + 两类文案 + 不产 proposal + 范围 0 条目逐字保留 | **pass** | `grep -n "class MissingGeneratorInputError" skills/rdd-builder/scripts/generate_full_proposal.py:39`（子类 `ValueError`）；CLI 直跑：缺 `## 关键场景` ⇒ rc=1、stdout 空、stderr `缺少生成器输入段 \`scenarios\`（可接受来源标题：关键场景 / Scenarios）`；标题存在但正文空 ⇒ rc=1、stderr `段 \`scenarios\` 存在但为空…`；`pytest tests/unit/test_generate_full_proposal.py` ⇒ `test_legacy_comma_scope_is_preserved_verbatim` 通过（范围 0 条目仍保留原文 + stderr 提示、不触发拒绝） |
| AC-2 双契约稿 ⇒ 生成器 5 段非空 + `## Acceptance` ≥3 `- [ ]` | **pass** | 直跑完整稿：rc=0，输出含 5 段、`## Acceptance` 3 个 `- [ ]`；bats `test_brainstorm_hardgate.bats` 用例 7 断言同上 |
| AC-3 5 段候选单一真源（`_lib/improvement_section_contract.py::GENERATOR_INPUT_CANDIDATES`）+ gate 经 python 读常量（无 bash 数组）+ doctor/单测同源 + 漂移断言 | **pass** | `tests/unit/test_improvement_section_contract.py` 6 passed：`test_generator_reads_single_source_not_literal_candidates`（导入了常量 + 无写死候选列表正则）、`test_gate_reads_single_source_not_bash_array`、`test_doctor_check_references_same_constant`；`git diff` 确认 gate Check 1 旧 bash 数组已删，改为 `PYTHONPATH=… python3` 读 `GATE_REQUIRED_SECTION_GROUPS` |
| AC-4 跨契约两条断言：缺 `## 关键场景` ⇒ gate exit 1；过 gate 的稿 ⇒ 生成器 5 段非空 + Acceptance ≥3 checkbox | **pass** | `bats tests/integration/test_brainstorm_hardgate.bats` ⇒ 7/7 ok（含 `missing ## 关键场景 section fails (exit 1)` 与 `跨契约：过 gate 的稿 ⇒ 生成器 5 段非空 + Acceptance ≥3 checkbox`） |
| AC-5 `from_roadmap.py` / `from_issue.py` 模板产出必然满足两契约（单测跑模板→gate→生成器） | **pass** | `pytest tests/unit/test_from_roadmap_template_contract.py tests/unit/test_from_issue_template_contract.py` ⇒ 2 passed（模板成文后跑 gate exit 0 + 生成器 5 段非空 + `## Acceptance` ≥3 checkbox） |
| AC-6 `doctor --category improvement-generator-input`：分段计数 + 名单 + 确认时点（`scenarios` 缺失 > 0）；每份缺段稿一条 Finding；无目录 0 finding | **pass** | 真仓直跑 ⇒ `确认时点 2026-12-27: 150/413 份 improvement 缺生成器输入段；分段计数: why=12, scope=15, scenarios=148, constraints=29, acceptance=13；名单: …`，rc=1，`Summary: 0 CRITICAL · 150 WARNING · 1 INFO`；单测 `test_reports_missing_generator_input_fixture` 断言 1 WARNING/份 + 1 INFO 摘要；`test_one_finding_per_improvement_even_with_multiple_missing`；`test_no_improvements_dir_returns_no_findings` ⇒ `[]` |
| AC-7 巡检面不自证（合成夹具必报）；WARNING + `_GATES["advisory"]`（blocking=False）；`doctor --category` exit 1；`doctor.sh --gate advisory` 仍绿；structural 不含它 | **pass** | 单测 `test_doctor_improvement_generator_input.py`（5 passed：合成夹具必报、advisory 注册、structural 未含、blocking False、CLI exit 1）；真仓 `doctor.sh --gate advisory` ⇒ `✅ rdd-doctor advisory gate: all 9 categories pass (5 with warnings)` rc=0，其中 `⚠️ improvement-generator-input (critical=0 warning=150 info=1)` |
| AC-8 `theme_matches` 函数体未变；章节清单增补发生在 Check 1；Why/What Changes 双计保留 | **pass** | `git diff cf3896af a888fa22 -- skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` ⇒ diff 不触及 `theme_matches`（84–94 行）；Check 1 改为常量派生；`Check 2` 注释写明 `deliberate double-count with Check 1` |
| AC-9 文档同步（add-improve / brainstorm / gate 注释头 / rdd-doctor SKILL.md）+ 3 个 doctor bats 适配 | **pass** | `add-improve/SKILL.md:96` 必需章节列表（含 关键场景）、`:102/:120/:127` 口径改「必需章节」、示例含 `## 关键场景`；`brainstorm/SKILL.md:33` 5 段生成器输入单一真源口径；`rdd-doctor/SKILL.md:26` usage 行含 `improvement-generator-input`、`:72` 概览表新增行；`bats test_rdd_doctor.bats test_doctor_layout.bats test_rdd_doctor_skills_md_sync.bats` 全绿（合计 40 ok / 0 not ok 含 brainstorm 7 条） |
| AC-10 测试面迁移：3 个生成器单测 40 处调用 + 3 个 bats 夹具 + `test_phase0_partial_artifact.py`；空输入改「断言拒绝」；快照增拒绝集并刷新 | **pass** | `pytest` 目标集 88 passed（含 3 个生成器单测）；`grep -c "raises(MissingGeneratorInputError" tests/unit/test_generate_full_proposal.py` ⇒ 5；`test_generate_full_proposal_handles_empty_improvement` 断言 raises；快照实测 `corpus 413 / refused 150 / ok_with_sha 263`（`expected: refused` 无 sha256 断言 `test_refusal_set_is_recorded_without_sha256` 通过）；bats 夹具迁移 10 个文件（phase0/builder 系）全绿 |
| AC-11 P0 失败路径不留空 `openspec/changes/<name>/` 目录（端到端） | **pass** | `pytest tests/integration/test_phase0_partial_artifact.py` ⇒ 4 passed，含新增 `test_generator_refusal_leaves_no_empty_change_dir`（`not change_dir.exists()`）与 `test_delta_refusal_leaves_no_partial_artifacts` |
| AC-12 `.rddf/improvements/` 无既有稿件 M/D 行；快照刷新属允许改动 | **pass** | `git diff --name-status cf3896af a888fa22 -- .rddf/improvements` ⇒ 空输出 |
| AC-13 待审池缺段提醒（可 grep 点名缺失段）+ 不写任何文件 | **pass** | `pytest tests/unit/test_add_improve_pending_draft_check.py` ⇒ 2 passed（`bad-draft` 报缺段且含 `scenarios/关键场景`；`good-draft` 与 `已推迟` 不报；运行前后全树字节不变） |
| AC-14 本稿 `**delta**: modified generator-scope-extraction` + `**语义要求**` 过 `doctor --category improvement-delta-carrier` | **pass** | `RDDF_PROJECT_ROOT=$PWD bash skills/rdd-doctor/scripts/doctor.sh --category improvement-delta-carrier` ⇒ `✅ All 1 categories OK`（0 CRITICAL） |

## 三、失败项与路由建议

无失败项（14/14 pass）。

## 四、遗留清扫复核（验证顺序第 5 步）

- 新增/改动源码 grep `TODO|FIXME|XXX|HACK|breakpoint|pdb` ⇒ 无。
- 无注释掉的代码 / 被 skip 的测试 / 临时调试日志 / 未替换 mock。
- `tasks.md` 8/8 勾选（plan 42 checkbox 全勾）；`phase2_5_review.sh` 报 `tasks 8/8（已完成）`、`review-debt: found=0`。
- 验证顺序 1–3：`./test.sh --gates` 全绿；`./test.sh --quick` 全绿（unit 4628 passed）；
  全量回归 `./test.sh --full --regression` ⇒ `新增失败: 0` / `✅ ALL PASSED`（EXIT=0；
  unit 4628 passed 6 skipped / integration 185 passed）。
- 范围外观察（未修，已还原）：`_lib/post_flow_wrap.sh` 被 `test_rdd_boot_brief_rename.bats` 脏写 ⇒ `git checkout --` 还原。

## 五、已用轮次

1 / 3。
