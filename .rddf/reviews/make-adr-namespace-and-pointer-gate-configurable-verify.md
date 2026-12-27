# make-adr-namespace-and-pointer-gate-configurable — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/make-adr-namespace-and-pointer-gate-configurable` 的 tip
> `2b5154c9`（已合入 master `f0ebc418`）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-make-adr-namespace-and-pointer-gate-configurable.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`）
> 判据取自 `openspec/changes/make-adr-namespace-and-pointer-gate-configurable/proposal.md` 的 `## Acceptance` 16 条。

## 一、判据来源

- 优先级 2：`openspec/changes/make-adr-namespace-and-pointer-gate-configurable/proposal.md`（与
  `.rddf/improvements/make-adr-namespace-and-pointer-gate-configurable.md` AC 一致）。
- 优先级 1（用户口头）：自主推进直到归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 系列形态悬空引用被指针闸报出 | **pass** | `test_series_dangling_reference_is_reported`（`unresolved == [{"file":"roadmap.md","ref":"ADR-CEP-0099","count":1,"baseline":0}]`）；`test_series_dangling_reference_fails_gate`（CLI exit 1 且 stdout 含 `ADR-CEP-0099`） |
| AC-2 失明防护 | **pass** | `test_blindness_when_tokens_exist_but_no_reference_parses`（`blindness is True`、`passed is False`、findings 含 `失明`）；`test_arch_alignment_blindness_sets_message`（detail message 含 `失明`） |
| AC-3 失明负例 | **pass** | `test_no_blindness_without_adr_like_text`（无 ADR 类文本 ⇒ 不报失明且 passed）；`test_no_blindness_on_empty_scan_surface`（scanned_files==0 ⇒ 不报失明）；`test_excluded_blindness_does_not_trigger` |
| AC-4 单一真源断言 | **pass** | `test_no_runtime_consumer_defines_its_own_four_digit_pattern`：四文件均含 `adr_namespace` 且不含 `ADR-(\d{4})` / `_ADR_REF_RE`；resolver 为 `_lib/adr_namespace.py` 唯一；`ADR_TOKEN_PROBE` 在 `adr_namespace.py` 且在源码断言中明示例外 |
| AC-5 基线只减不增 + 键含引用文本 + 闸不改基线 | **pass** | `test_baseline_allows_existing_and_blocks_growth_and_new_ref`（基线内通过、count 1→2 红、同文件换新 ref `ADR-CEP-0088` 红；check 前后基线字节相同） |
| AC-6 基线 guard（缺/空 + findings ⇒ 失败） | **pass** | `test_missing_baseline_with_findings_fails`（`baseline_error` 含 `基线文件不存在`）；`test_empty_baseline_with_findings_fails`（read 抛 `PointerBaselineError`、check 失败）；`test_no_findings_without_baseline_passes`（无 findings 无基线通过） |
| AC-7 `--write-baseline` 缩表入口 + 拒绝增长 + 原子写 | **pass** | `test_write_baseline_ratchet_and_atomic`（首次创建成功；增长 ⇒ exit 1 + 含 `ratchet` + 基线字节不变；删项后写入 `entries == {}` 且闸转通过；无 `.tmp` 残留）；实现为 tmp + `os.replace` |
| AC-8 排除类生效 | **pass** | `test_excluded_paths_not_reported_not_baselined_not_blind`（`scanned_files == 1`、legacy 不进基线、不报红）；`test_excluded_blindness_does_not_trigger`（排除类内 ADR 类文本不触发失明） |
| AC-9 多族共存 + `digits=0` | **pass** | `test_multi_family_coexistence` / `test_digits_zero_allows_unpadded_ids`（ADR-X12）；`test_multifamily_and_digitless_namespace`（三族 ADR 文件 + roadmap 引用通过；悬空 `ADR-CEP-0099` 报出） |
| AC-10 `arch_audit_check` 无 `ADR-0000` + 缺省断言不变 | **pass** | `test_arch_audit_no_family_match_never_reports_adr_0000`（snippet 含 `no ADR id matched the configured namespace` 且 `ADR-0000` 不出现）；`test_default_repo_audit_unchanged`（`latest: ADR-0001`）；既有 `test_arch_audit_check.py` 26 passed |
| AC-11 既有 `ADR-NNNN` 仓逐字不变 | **pass** | `test_default_reference_extraction_is_unchanged` / `test_default_filename_extraction` / `test_default_namespace_without_config`；既有 `test_arch_quality_gate.py` 62 passed（clean / 缺 roadmap 用例）、`test_adr_index_generator.py` / `test_adr_index_gate.py` 29 passed、`test_write_arch_handoff.py` 等 154 passed |
| AC-12 `arch_alignment` 失明防护 + detail message | **pass** | `test_arch_alignment_blindness_sets_message`：`report.detail["arch_alignment"]["passed"] is False`、`"message"` 含 `失明`、`"arch_alignment" in report.warnings`；`test_arch_alignment_invalid_config_message`（配置问题 message）；既有 clean 用例绿（62 passed） |
| AC-13 canonical ID + 跨树兼容 | **pass** | `test_handoff_id_and_canonicalize_id`（`ADR-0012`→`0012`、`ADR-CEP-0012`→`CEP-0012`、`0001`↔`ADR-0001`）；`test_write_arch_handoff_series_ids_and_default_unchanged`（系列 `["CEP-0001","CEP-0002"]` / 缺省 `["0001"]`）；`test_cross_tree_notice_with_legacy_handoff_is_absent`（旧 handoff `["0001"]` 无 `adr_fingerprint` notice） |
| AC-14 `adr_index_generator` 缺省不变 + 系列用 resolver | **pass** | `test_adr_index_generator_series_readme`（`number == "CEP-0001"`、render `[ADR-CEP-0001]`、`check_readme == []`、未知引用 `ADR-CEP-0099` 报出）；`test_adr_index_generator_default_scan_unchanged`（>=35 且 number 全数字）；`test_repo_readme_is_consistent` 绿 |
| AC-15 配置非法 fallback + 默认扫描面 + 模板排除 | **pass** | `test_invalid_namespace_config_falls_back_with_problems` / `test_broken_yaml_falls_back_with_problem`（默认 + problems 非空）；`test_default_scan_surface_is_roadmap_and_theme_docs`（scanned==2，模板/无关目录跳过）；`test_config_schema_namespaces_scan_exclude_valid` + 4 非法形态 `ConfigError`；`test_invalid_namespace_config_is_explicit_not_silent`（problems/findings 显式） |
| AC-16 判别力 + 文档 + 门 | **pass** | 变异记录：把 `AdrNamespace.reference_regex` 临时改成硬编码 `\bADR-(\d{4})\b` ⇒ `pytest tests/unit/test_adr_series_e2e.py tests/unit/test_adr_pointer_gate.py -q` ⇒ **17 failed / 18 passed**；恢复后 **47 passed**（namespace 12 + pointer 18 + e2e 16 + doc 1）；`test_docs_mention_namespaces_and_pointer_gate`（rdd-arch SKILL 与 USAGE 含 `adr.namespaces`/`adr-pointer-baseline.json`/`失明`/`pointer_exclude`）；`./test.sh --gates` 全绿；`./test.sh --quick` 4736 passed；`./test.sh --full --regression` ⇒ `EXIT=0` / `✅ ALL PASSED` |

## 三、失败项与路由建议

无失败项（16/16 pass）。

## 四、遗留清扫复核（验证顺序第 5 步）

- 新增/改动源码 grep `TODO|FIXME|XXX|HACK|breakpoint(|pdb` ⇒ 无（`phase2_5_review.sh` 报 `found=0`，
  `exempted=2 sources=placeholder` 为既有豁免来源）。
- 无注释掉的代码 / 被 skip 的测试 / 临时调试日志 / 未替换 mock。
- `tasks.md` 8/8 勾选；plan 40 checkbox 全勾；`phase2_5_review.sh` 报 `tasks 8/8（已完成）`。
- 验证顺序 1–3：`./test.sh --gates` 全绿；`./test.sh --quick` 全绿（4736 passed, 6 skipped）；
  全量回归 `./test.sh --full --regression` ⇒ `新增失败: 0` / `✅ ALL PASSED` / `EXIT=0`。
- 范围外观察：`_lib/post_flow_wrap.sh` 被测试脏写（已知）⇒ `git checkout --` 还原（未随 commit）。
- 剩余硬编码消费点（Out of Scope 明示）登记 `另案（backlog：adr-namespace-remaining-consumers）`。

## 五、已用轮次

1 / 3。
