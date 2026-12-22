# 验收报告 — ac-verdict-cache-schema-v3-drift

> 实现分支：`openspec/ac-verdict-cache-schema-v3-drift`（tip `c9ee965d`）
> worktree：`.rddf/wt/ac-verdict-cache-schema-v3-drift`
> 执行模式：worktree
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-ac-verdict-cache-schema-v3-drift.json`（`codebase_commit = c9ee965d775b59b9a4d7e561e8364b143f9e8a1c`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/ac-verdict-cache-schema-v3-drift/proposal.md` 的 `## Acceptance` 段 —— **10 条**（AC-1 … AC-10）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（版本口径两条分列）** | **pass** | schema 顶层 `version.const == "v1"`；`properties.version == 3`、`properties.schema_version == 3`；`pytest tests/unit/test_schema_version_field.py` 通过 |
| **AC-2（schema 描述真实 v3 写格式）** | **pass** | `status` enum 含 `partial`；`evidence` 为 `minItems: 1` 的 `{tool, query, result_summary}` 对象数组；`reasoning` `minLength: 1`；`ac_id` pattern `^AC-\d+$`；顶层含 `verification_state`（允许 null）/`failed_acs`/`implementation_ref`（允许 null）/`source`/可选 `ac_fingerprint`/`ac_source`/`ac_source_reason`；8 份真实 v3 cache 样本 validate 0 错 |
| **AC-3（契约测试矩阵）** | **pass** | `pytest tests/unit/test_verdict_cache_schema_contract.py -q` ⇒ 8 passed（默认参数 / ac_fingerprint / ac_source_reason / 0-AC 豁免 / partial / 两种 ran_by / enum+pattern 联动 / v2 可读）；定向 166 passed |
| **AC-4（既有单测改写）** | **pass** | `tests/unit/test_ac_verdict_cache_schema.py` 按 v3 改写（11 个 test 函数，`version.const=="v1"` 断言保留，文件保留）；docstring 说明保留依据（`spec remove-ac-verifier-completely:74`） |
| **AC-5（v2 可读性不回归）** | **pass** | `test_v2_cache_still_readable` + `test_verifier_cache_v2.py` passed；schema 不做 anyOf 双形 |
| **AC-6（README 版本行同步）** | **pass** | `docs/schemas/README.md:98` Version = v3；`:104` 注更新为 v1→v2→v3 |
| **AC-7（消费者白名单核销）** | **pass** | `grep -rn ac_verdict_cache_schema` 命中仅白名单（自身单测、新契约测试、`test_schema_version_field.py`、README、spec:74、CHANGELOG、.rddf 历史、本 change） |
| **AC-8（登记行）** | **pass** | `improvement-approved.md:14` 含本提案行（批准时随行从 suggestions 移出，符合 AC 括注） |
| **AC-9（已知限制登记）** | **pass** | improvement M-6 行 + AC-9 行登记：`Draft7Validator` 默认不查 `format`（`ran_at`）；`codebase_commit="unknown"` 恰过 `minLength: 7` 是巧合（不改） |
| **AC-10（门）** | **pass** | 定向 pytest 166 passed；`./test.sh --gates` ⇒ ALL PASSED；`openspec validate ac-verdict-cache-schema-v3-drift --strict` valid（`.openspec.yaml` `skip_specs: true`，无 capability spec 拥有该 schema 契约） |

## 3. 全量验证（worktree `./test.sh --full --regression`）

- `pytest unit` 4346 passed / 6 skipped；`pytest integration` 184 passed。
- 唯一失败 = `coverage baseline gate`（11 个文件 below floor）—— worktree 下 `.rddf/state/` 被 gitignore ⇒
  `tests/unit/test_planner_feedback_kind_checks.py::test_repo_level_properties_hold` 被 skip（`real repo state absent (gitignored in a worktree)`）⇒
  该文件覆盖度在 worktree 下偏低。**主仓跑 `check_coverage_baseline.py` ⇒ `310 files OK`** ⇒ worktree 模式产物，非本 change 回归。
- 新增失败 0。

## 4. 实施期注记

- 改动仅 `_lib/schemas/ac_verdict_cache_schema.json`、`docs/schemas/README.md`、`tests/unit/test_ac_verdict_cache_schema.py`、新增 `tests/unit/test_verdict_cache_schema_contract.py`、`.openspec.yaml`（skip_specs）；`cache.py` 读写语义未动。
- `ac_id` pattern 从 `^AC-[0-9]+$` 改为 `^AC-\d+$` —— 与 `protocol.VERDICT_ITEM_SCHEMA` 逐字一致（契约联动测试要求精确相等）。
- P2.5 用户显式选择 `1) merge`（HARD pause 未被代拍板）。
- 归档期（`openspec_tracked=false`）：先 merge 分支（`80ce9fa9`）再 `phase3_archive.sh`；主仓未跟踪的 `.rddf/plans/ac-verdict-cache-schema-v3-drift.md` 按 merge 预检提示删除后合并。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（`review-debt: found=0`） |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无 |
| 范围外 | 未改 `cache.py` 读写语义、未做 v2/v3 anyOf 双形、未接生产侧 schema 校验、未修 `SKILL.md` `errored` 漂移（另案 backlog）、未修 worktree coverage 基线（既有环境问题） |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 10/10 AC pass
