# Verification Report — fix-deferral-census-project-scope

- change: `fix-deferral-census-project-scope`
- verdict: **PASS** (10/10)
- verified_at: 2026-12-26
- codebase_commit (branch tip): `98dc4aa5871a892120f02998235546656f2de74e`
- evidence: 命令输出 / pytest / 人工跨仓复核

## AC 结果

| AC | 结果 | 证据 |
|---|---|---|
| AC-1 跨项目不引用工具仓路径 | PASS | `tests/unit/test_deferral_registration_check.py::test_no_census_doc_does_not_fake_literal_path`、`test_terminal_deferrals_become_one_info_summary`：tmp 项目无 `docs/audit/` 时 `file=="docs/audit"`（相对、非绝对、无 `..`）；hint 不含任何 `docs/audit/deferral-registration-census-` 字面路径、不含工具仓绝对路径；含 `gen_deferral_census.py` + `--project-root .` |
| AC-2 项目内存在则指向自己 | PASS | `test_project_local_census_is_used`：放入 `docs/audit/deferral-registration-census-2026-12-24.md` ⇒ `file` 指向该相对路径、hint 含该路径且含 `gen_deferral_census.py` |
| AC-3 工具仓自身 | PASS | `run('.')` 实测：INFO `file=docs/audit/deferral-registration-census-2026-12-24.md`，snippet=`count=108 terminal/historical deferrals (census)`；`len(scan_terminal_findings('.'))==108` 动态一致（未写死） |
| AC-4 多份清单取最新 + 非严格名忽略 | PASS | `test_latest_strict_date_wins_and_loose_names_ignored`（2026-11-01/2026-12-24 + `-full`/`batch2`/无日期/非零填充 ⇒ 选 2026-12-24）；`test_invalid_date_name_is_ignored`（2026-13-99 ⇒ 回落 `docs/audit`） |
| AC-5 生成器输出 schema + 列值 | PASS | `tests/unit/test_gen_deferral_census.py::test_schema_columns_and_row_count`（6 列表头、数据行数==`len(scan_terminal_findings)`==2、improvements 行 label=`improvement 终态（已归档）`、reviews 行=`reviews 面（历史审查留痕）`）；`test_idempotent_bytes`（同 `--date` 字节一致）；`test_empty_project_yields_zero_rows`；`test_deferred_is_a_terminal_label` |
| AC-6 端到端：生成器 → doctor 指向真实产物 | PASS | `test_generator_then_doctor_points_at_new_census`：缺省 `--out` 生成 ⇒ `run(root)` INFO.file 指向新产物、无 WARNING、`scan_terminal_findings` 计数不变 |
| AC-7 doctor 仍只读 + 路径异常容错 | PASS | `test_run_is_read_only`（文件集合+字节前后不变）；`test_docs_audit_is_a_file_is_tolerated`（`docs/audit` 为普通文件 ⇒ 按无清单返回 INFO、不抛异常、无 WARNING） |
| AC-8 生成器边界 + 外部 cwd | PASS | `test_out_in_scan_dirs_is_refused`（`.rddf/reviews`/`.rddf/improvements` ⇒ exit 2 且不建文件/父目录）；`test_out_scan_dirs_bypass_with_dotdot_and_absolute_refused`（`..` 与绝对路径绕过均拒绝）；`test_default_out_creates_parent_dir`；`test_generator_from_external_cwd`（cwd ≠ 项目根 ≠ 工具仓）；`test_rddf_project_root_env_default`（缺省读 `$RDDF_PROJECT_ROOT`） |
| AC-9 残留清零 + 既有测试适配 + 语料快照 + 门禁 | PASS | `grep -rn CENSUS_DOC skills/ _lib/ tests/` 无命中；`test_deferral_registration_check.py` 已改为按项目解析断言；`tests/fixtures/proposals_corpus_snapshot.json` 已刷新（`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，402 improvements）；`./test.sh --gates` ALL PASSED；`./test.sh --quick` 4550 passed, 6 skipped |
| AC-10 真实跨仓人工复核（非 CI） | PASS（人工） | 对 `<CppTLM-repo>`（本机路径 `/workspace/main/CppTLM`）只读执行：`count=135 == len(scan_terminal_findings(...))`；INFO `file=docs/audit`，hint 为 `python3 ~/.agents/skills/rdd-doctor/scripts/gen_deferral_census.py --project-root .`；全量 findings 无任何 `rdd-workflow` 路径；`<CppTLM-repo>/docs/audit/` 不存在、未创建；CppTLM `git status --porcelain` 21 条均为既有 `M`、0 条 untracked（复核前后无变化）。备注：count=135（非 132）因该仓并行演进，印证“不写死 count”。 |

## 结论

实现满足 AC-1..AC-10；定向/回归/门禁均绿；跨仓复核无误指、无副作用。可归档。
