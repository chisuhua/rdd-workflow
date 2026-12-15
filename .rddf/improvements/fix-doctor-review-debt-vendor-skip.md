---
优先级: P2
来源: 2026-12-14 CppHDL spoke 实测 —— `rddf doctor --category review-debt` 报 20 条 `unticketed-marker`，全部位于
  git 子模块 `third_party/verilator/test_regress/**` （vendor 源码），并非本仓待办债务。
阶段: phase-4
分类: bug-fix
类型: fix
主题: rdd-doctor / vendor 噪声
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（名字枚举定案 + 顺序契约 + 正向对照替换变异测试）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
---

**优先级**: P2 | **来源**: CppHDL spoke 反馈（2026-12-14） | **阶段**: phase-4 | **分类**: bug-fix | **类型**: fix

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M7-1 **二选一必须现在定** | 草稿并列「名字枚举」与「含 `.git` 的通用判定」两条 ⇒ 设计权旁落给 builder | **采纳（定案）**：**名字枚举 + 可扩展**（`third_party` / `vendor` / `external` 内置 + `project.yaml` 的 `doctor.review_debt.vendor_dirs` 追加）；**否决**「含 `.git` 判定」—— 理由：会**静默吞掉**「核心源码放 submodule」的仓，且需额外区分 `.git` 文件（submodule）与 `.git` 目录（嵌套 clone）+ 嵌套两层 |
| M7-2 **顺序契约缺失** | 内置跳过 / allowlist / 扫描三者谁优先？被 patch 过的 vendor 里的真 TODO 怎么办？ | **采纳**：写进 What Changes 与 Impact：**内置跳过 > allowlist > 扫描**；allowlist **不能**把 vendor 加回来；要 opt-in 回来需显式开关 ⇒ **另案（backlog：review-debt-vendor-scan-opt-in）** |
| M7-3 **AC 含变异测试** | 「判别力自证：删掉 vendor 排除项 ⇒ vendor 条目复现」= 要求实施者**改自己的代码**来验证 | **采纳**：换成两条**正向对照**：`third_party/x/a.py` 不报 + `src/third_party/a.py` **报**（后者钉住「只对顶层生效」的语义） |
| M7-4 **缺「只对顶层生效」断言** | 跳过必须只对**顶层**目录生效（`rel.parts[0]`），否则 `src/third_party/a.py` 会被误跳 | **采纳**：写入 AC |
| M7-5 **同族噪声未登记** | `build/`、`.venv`、`dist` 里仍可能有含裸标记的 `.py` 副本 ⇒ 同族噪声 | **采纳**：写入 Impact 的边界（**不在本提案**处理 ⇒ **另案（backlog：review-debt-build-artifact-noise）**） |
| M7-6 **边界** | vendor 目录名大小写（`Third_Party`）、符号链接 vendor 目录、被 patch 的 vendor | **采纳**：大小写与符号链接写入 design 的边界清单（不做大小写不敏感匹配，避免误跳）；「被 patch 的 vendor」由 M7-2 的 opt-in 通道承接 |

## 背景与问题（Why）

`skills/rdd-doctor/scripts/checks/review_debt_check.py:48`
`_SKIP_TOP_DIRS = (".rddf", "node_modules", "__pycache__", ".git")` —— **不含** `third_party`。
扫描面为 `.py/.sh/.bats`（`:47`），`third_party/verilator/test_regress/**` 含 20 个无 ticket 的
`TODO/FIXME` ⇒ 被计为 review-debt，但那是 vendor 子模块，**不可**也不应在本仓补 ticket。

## 变更内容（What Changes）

> **与 `add-review-debt-vocabulary-config` 的关系**：那条解决「spoke 自有含标记工具文件」（per-repo allowlist）；本条解决「vendor 子模块」（内置默认跳过 `third_party/` 等）。机制不同、互补，可各自独立实施；若 allowlist 落地，`third_party/` 仍宜作**内置默认**跳过（不要求每个 spoke 手工登记 vendor 目录）。

- `_SKIP_TOP_DIRS` 增 `third_party` / `vendor` / `external`（**名字枚举 + 可扩展**：另加 `project.yaml` 的 `doctor.review_debt.vendor_dirs` 让项目追加自己的 vendor 目录名）。
  - **Rejected alternative**：「跳过含 `.git` 的顶层目录」的通用判定 —— 会**静默吞掉**「核心源码放 submodule」的仓，且需额外区分 `.git` 文件（submodule）与 `.git` 目录（嵌套 clone）+ 嵌套两层 ⇒ 否决（理由见 metis M7-1）。
- **顺序契约（写死）**：**内置跳过 > allowlist > 扫描** ⇒ `add-review-debt-vocabulary-config` 的清单**不能**把 vendor 目录加回扫描面；要把 vendor 纳入扫描需显式开关（**另案（backlog：review-debt-vendor-scan-opt-in）**）。
- 加用例：`third_party/x/a.py` 含裸 `TODO` ⇒ 不报；`src/third_party/a.py` 含裸 `TODO` ⇒ **仍报**（钉住「只对**顶层**生效」的语义，`rel.parts[0]`）。

## 验收标准（Acceptance）

- [ ] **AC-1（vendor 不再计入）** 含 vendor 子模块的 spoke：`review-debt` 不再统计 `third_party/**`。
- [ ] **AC-2（只对顶层生效）** `src/third_party/a.py` 含裸 `TODO` ⇒ **仍报**（跳过只认顶层目录名）。
- [ ] **AC-3（反向对照）** 本仓（非 vendor）的裸 marker 仍被检出。
- [ ] **AC-4（判别力 = 两条正向对照，不要求实施者改代码）** ① `third_party/x/a.py` 含裸 `TODO` ⇒ **不报**；② `src/a.py` 含裸 `TODO` ⇒ **报**。（⚠ 原 AC「删掉 vendor 排除项 ⇒ 条目复现」= 把变异测试写进验收，要求实施者改自己的代码来验证 ⇒ 换成上面两条正向对照。）
- [ ] **AC-5（顺序契约）** vendor 目录同时出现在 `project.yaml` 的 `doctor.review_debt.vendor_dirs` 与 `add-review-debt-vocabulary-config` 的清单里 ⇒ **仍不报**（内置跳过优先）。

## 影响与边界（Impact / Out of Scope）

- 只调扫描范围，不改 marker / ticketed / placeholder 语义。
- 不修改 `third_party/` 任何文件。
- **已知边界与不处理项（2026-12-14 planner 复核 / metis M7-5）**：① `build/`、`.venv`、`dist` 里含裸标记的 `.py` 副本仍会被扫 ⇒ 同族噪声，**另案（backlog：review-debt-build-artifact-noise）**；② vendor 目录名**大小写**不敏感匹配、符号链接 vendor 目录 ⇒ 写入 design 的边界清单（不做大小写不敏感匹配，避免误跳）；③ 被 patch 过的 vendor 里的**真** TODO 默认被跳过 ⇒ 需显式 opt-in（**另案（backlog：review-debt-vendor-scan-opt-in）**）。
