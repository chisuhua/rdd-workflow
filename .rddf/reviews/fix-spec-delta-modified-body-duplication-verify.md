# 验收报告 — fix-spec-delta-modified-body-duplication

- **判据来源**：`openspec/changes/fix-spec-delta-modified-body-duplication/proposal.md` 的 `## Acceptance`（AC1–AC5；对应已批准的 improvement）
- **实现锚点**：`openspec/fix-spec-delta-modified-body-duplication` 分支 tip（见 verdict cache 的 `codebase_commit`）
- **判定载体**：`.rddf/state/verifier/.ac-verdict-fix-spec-delta-modified-body-duplication.json`（verdict cache v2）
- **已用轮次**：verifier 第 1 轮（上限 3）

## 逐条判定

| AC | 判定 | 证据（命令 / 输出摘要） |
|---|---|---|
| AC1 MODIFIED 正文 = 作者正文（红→绿） | **pass** 0.95 | `pytest tests/unit/test_spec_delta_generator_modified.py::test_modified_body_is_author_body_not_main_spec_body` —— 修复前 **RED**（主 spec 旧正文短语 `Corpus regression MUST be asserted by a checked-in` 仍在输出里），修复后绿 |
| AC2 场景守恒不倒退 | **pass** 0.95 | 同一文件 13 passed（同名替换 / 未提及保留 / 缺失报错 / 版本分流全绿）；`pytest tests/unit/` ⇒ 3846 passed / 2 skipped |
| AC3 真实语料断言 | **pass** 0.90 | `test_archived_corpus_has_no_old_body_leftover`（语料 = **已归档** improvement `fix-commit-gate-generator-fake-green`）⇒ 旧正文短语 `count == 0` |
| AC4 变异 | **pass** 0.90 | 把 `out = [title, …]` 改回 `out = [header, …]` ⇒ **AC1 与 AC3 两条断言同时红**；已 revert（工作树 clean） |
| AC5 门 | **partial** 0.60 | `./test.sh --gates` ✅；`openspec validate --all` 170 passed / 0 failed；`pytest unit` 3846 ✅ / `integration` 195 ✅；`./test.sh --full --regression` ⇒ 8 条**既有红** |

## AC5 的 caveat（必须随归档一起读）

`./test.sh --full --regression` 报 **8 条新增失败**（已知失败 4），与上一个 change 的清单**逐条相同**：

| 条数 | 归属 | 登记 |
|---|---|---|
| 7 | verifier 发现改为 disk 派生后的过期判据（`scan_queue` / `skip` / `hook-provider`） | `fix-verifier-discovery-stale-assertions` |
| 1 | `skills/rdd-planner/SKILL.md:60` 引用仓库内 `docs/`（违反 skill 层自包含） | `fix-rdd-planner-skill-external-docs-ref` |

- 全部在**主仓 HEAD（无本次改动）复现**；`git diff master..HEAD` 不含任何 verifier / skill-layer 文件；
- **不采用**「刷新 `KNOWN_FAILURES.txt` 吸收失败」。

⇒ **本 change 引入的回归 = 0**；AC5 判 `partial` 而非 `fail`。

## 本 change 自己的 delta

- 落点：`openspec/changes/fix-spec-delta-modified-body-duplication/specs/spec-delta-generator-fidelity/spec.md`
- 由**修好后的生成器**产出（顺序约束见 design D-3：先修实现，再用它生成自己的 delta，避免把缺陷写进自己的 delta）
- 场景守恒：`#### Scenario:` 3 条（既有场景全在）；旧正文短语 **0** 命中；`openspec validate --all` 170/0
- `.openspec.yaml` 的 `skip_specs: true` 已移除（P0 阶段用它保持门绿，delta 落地后不再需要豁免）

## 遗留清扫

| 检查 | 结果 |
|---|---|
| 范围内 TODO / 半截实现 / 注释掉的代码 / 调试日志 | 无 |
| 被 skip 的新增测试 | 无 |
| 变异演练残留 | 已 revert（`git status` clean；`grep MUTANT` 0 命中） |
| 未替换的 mock | 无 |
| 未登记的 deferral | 0 条（段 2「两份 capability 的 MODIFIED delta」已在本 change 的 design §5 与本报告记录，作为**下一个 change** 执行） |

## 顺带更正的口径错误（不计入本 change 的功能范围）

本 change 实施期发现并更正了一处**判据口径错误**：多处 AC 写的 `openspec validate --all --strict` 在本仓**恒红**
（strict 把 warning 升成 error；实测 25 passed / 145 failed），本仓真正的门是 `openspec validate --all`（170/0）。

- 已更正：本 change 的 improvement / design / plan、面 B/C improvement 的 AC7、父稿 `fix-worktree-mode-integrity` 的 AC9；
- 已归档的 `fix-worktree-root-resolver-contract-verify.md` 追加「事后更正」段（判定不变，仅命令口径）。
