# 验收材料 — fix-deferral-registration-noise

> **状态**: 验收通过 — 11/11 AC pass（verdict cache: `.rddf/state/verifier/.ac-verdict-fix-deferral-registration-noise.json`）
> change: `fix-deferral-registration-noise` · 实施分支 `openspec/fix-deferral-registration-noise` · 实施提交 `594027b0`

## 实施摘要

- `_lib/deferral_registration.py`：
  - **引用不算 deferral**：`_bare_phrases_in`（唯一实现）+ `has_bare_phrase` 薄封装 ——
    引号（`「」` / `“”` / `""`）、反引号代码形态、术语列举行（≥2 个不同措辞）不算；同文档内裸措辞仍算；
  - **登记形态三则**：`has_registration_target(line, project_root=None)` =
    既有 `已登记：` / `backlog：` 标记 **或** 行内反引号 slug 且 `.rddf/improvements/<slug>.md` **真实存在**；
    `project_root=None` 时只认标记形态（不做文件系统检查）；
  - **终态判定**：`is_terminal_document(path, project_root, statuses=None)` / `_is_terminal_rel`：
    `.rddf/improvements/*.md` 复用 `_lib.dashboard.improvement_status.classify_improvement_status`
    ⇒ `is_terminal=True` 或 `label == "已推迟"` 静默；`.rddf/reviews/**` 恒历史（**例外**：`.rddf/reviews/debt/**`
    是 ADR-0014 D6 的活跃债务载体，保持活跃）；缺失/无法解析 `状态` ⇒ fail-closed 仍报；
  - `scan_project` 只返回**活跃文档**的 finding；新增 `scan_terminal_findings`（普查输入）；
  - `stale_exemptions` 改用**同一套有效扫描**（引号 + 登记形态 + 终态判定）；
  - `scan_text(text, path="")` / `is_registered(line)` 签名与既有断言不变；删除死函数 `_phrases_in`。
- `skills/rdd-doctor/scripts/checks/deferral_registration_check.py`：WARNING 只报活跃面（+ 既有 stale 豁免警告）；
  终态文档的未登记 deferral ⇒ **一条 INFO**（`snippet` 含 `count=<N>`，`fix_hint` 含
  `docs/audit/deferral-registration-census-2026-12-24.md`）；新增常量 `CENSUS_DOC`。
- `docs/audit/deferral-registration-census-2026-12-24.md`（**用户交付物**）：108 条终态 deferral，
  逐条 `来源文档` / `行号` / `短语` / `文档终态判定` / `建议动作`；落 `SCAN_DIRS` 之外 ⇒ 自身 0 finding。
- `.rddf/deferral-exemptions.txt`：删除 **34** 条已失效条目（**只删不增**，剩余条目 0）。
- 测试：新增 `tests/unit/test_deferral_registration_rules.py`（14）与
  `tests/unit/test_deferral_registration_check.py`（5）；既有 `tests/unit/test_deferral_registration.py` 不改且全绿。

## 本仓实测（改动前后，同口径）

```
# 改动前（主仓，old code）
$ rddf doctor
Summary: 0 CRITICAL · 70 WARNING · 7 INFO
按类别: deferral-registration 60 / arch-audit 4 / migration-residue 2 / plan-tdd 2 /
        ai-context-bootstrap 1 / roadmap-backup.stale-snapshot 1

# 改动后（worktree 根，new code）
$ RDDF_PROJECT_ROOT=<worktree> python3 -m _lib.cli doctor
WARNING 按类别: ai-context-bootstrap 1 / arch-audit 4 / migration-residue 2 / plan-tdd 2
（deferral-registration 0 条；其它类别未减少 —— roadmap-backup 1 条依赖 .rddf/state 备份，worktree 无 state）
INFO: deferral-registration count=108 terminal/historical deferrals (census)
```

## AC 逐条证据

| AC | 证据 |
|---|---|
| AC-1（噪声归零） | 上表实测 60 → 0；`test_repo_has_zero_deferral_registration_warnings` 绿 |
| AC-2（守卫力保留） | `test_active_bare_deferral_is_a_warning` / `test_pending_and_approved_are_active` 绿 |
| AC-3（登记形态三则） | `test_registration_forms_are_accepted` 绿（已登记：/ backlog：/ 真实反引号 slug） |
| AC-4（假载体不算登记） | `test_fake_slug_is_not_a_registration` 绿 |
| AC-5（终态判定 + reviews 面） | `test_terminal_samples_are_silent` / `test_deferred_improvement_is_in_the_silent_set` / `test_pending_and_approved_are_active` / `test_missing_or_garbage_status_fails_closed` / `test_reviews_surface_is_historical` 全绿；`test_debt_record_path_separation.py` 绿（reviews/debt 例外，见下） |
| AC-6（普查不丢 + 自扫 0） | `test_census_doc_exists_and_is_complete` / `test_terminal_deferrals_become_one_info_summary` 绿；census 行数 108 == 终态 finding 数 |
| AC-7（引用不算 deferral） | `test_quoted_mentions_are_not_deferrals` / `test_bare_phrase_in_same_doc_is_still_reported` 绿 |
| AC-8（豁免不增长） | `git diff cae22615..HEAD -- .rddf/deferral-exemptions.txt` 新增行 **0**、删除 34 |
| AC-9（签名兼容 + stale） | `tests/unit/test_deferral_registration.py` 全绿；`test_stale_exemptions_use_the_effective_scan` 绿 |
| AC-10（守卫能红） | 见下「变异验证」 |
| AC-11（门） | worktree `./test.sh --gates` ⇒ ALL PASSED（`openspec validate --all` 182 passed）；`pytest tests/unit/ -q` ⇒ **4446 passed, 6 skipped**；commit-gate 放行 |

## 变异验证（AC-10）

**变异 ①（终态判定恒 False）**：`_is_terminal_rel` 顶部临时 `return False`：

```
$ python3 -m pytest tests/unit/test_deferral_registration_rules.py::test_terminal_samples_are_silent \
                     tests/unit/test_deferral_registration_check.py::test_repo_has_zero_deferral_registration_warnings -q
2 failed
$ RDDF_PROJECT_ROOT=$PWD python3 -m _lib.cli doctor      # ⇒ Summary: 0 CRITICAL · 117 WARNING · 6 INFO
# 复原（cp 备份回原文件）后：2 passed
```

**变异 ②（去掉 slug 存在性检查）**：`has_registration_target` 改成「任何反引号 slug 都算」：

```
$ python3 -m pytest tests/unit/test_deferral_registration_rules.py::test_fake_slug_is_not_a_registration -q
1 failed
# 复原后：passed
```

**变异 ③（去掉「引用不算 deferral」判别）**：`_bare_phrases_in` 退回裸子串匹配（`p in line`）：

```
$ python3 -m pytest tests/unit/test_deferral_registration_rules.py::test_quoted_mentions_are_not_deferrals -q
1 failed
# 复原后：passed
```

（三次变异均当场复原，复原后定向测试 + 全量 unit + gates 全绿。）

## 已知偏差 / 备注

- **AC-5② 的 reviews 面**：AC 原文写「`.rddf/reviews/**` 的裸 deferral 不计 WARNING」，但已签批的
  ADR-0014 D6（`debt-record-path-corpus-collision` 的既有守卫 `tests/unit/test_debt_record_path_separation.py`）
  要求 `.rddf/reviews/debt/**` 必须仍被 deferral 扫描器报出 ⇒ 实现为
  「`.rddf/reviews/**` 恒历史，**除** `.rddf/reviews/debt/**`（活跃债务载体）」。本仓当前 debt receipt 的
  deferral 均带登记目标 ⇒ 对 AC-1 数值无影响（仍 0）。
- **AC-9 的 stale 口径**：AC 原文「`stale_exemptions` 在终态文件上不再恒判『可清理』」与 What-Changes 项 5
  「`stale_exemptions` 改用与 `scan_project` 同一套有效扫描」方向相反。按操作条款（同一套有效扫描 +
  AC-8「已失效条目清理后 AC-1 仍成立」）实现：终态文档不再需要豁免 ⇒ 判为 stale（可清理），34 条全部清理。
- **`specs/` delta**：improvement 未声明 `**delta**` ⇒ `.openspec.yaml` 置 `skip_specs: true`（同 C1/C2）。
- **语料快照**：本 change 归档后 C4 仍在队列 ⇒ 按 AC-11 由最后归档的 change 统一刷新。
- **commit-gate 的首轮失败**：`tests/unit/test_detectors.py::test_all_builtin_detectors_run_sequentially_under_500ms`
  在高负载（load avg ~17）下偶发超 3000ms 阈值（该测试 docstring 自述阈值已为抗载放宽到 3000ms），
  重试即绿，与本次改动无关。

## 遗留清扫复核

- 无新增 TODO / FIXME / 注释掉的代码 / 临时调试日志 / 被 skip 的测试 / 未替换 mock；
- 删除死代码：`_phrases_in`（改用 `_bare_phrases_in` 后无调用方）；
- 刻意保留：`.rddf/deferral-exemptions.txt` 的说明注释（含「规划批」那两条注释行未改，避免新增 diff 行）；
- census 文档为一次性生成、静态交付物（生成脚本未入库）。
