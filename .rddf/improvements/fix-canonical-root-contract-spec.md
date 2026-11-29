---
优先级: P1
来源: 段 2（父稿 `fix-worktree-mode-integrity` 面 A 段 2）；前置 `fix-spec-delta-modified-body-duplication` 已于 2026-11-29 归档；metis 第 1 轮（2026-11-29）
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-29 归档 `2026-11-29-fix-canonical-root-contract-spec` · capability = consolidate-resolve-project-root-helpers；very-long 冻结清单 -1）
主题: 让 canonical-root capability spec 与已落地的契约对齐 —— 消除「无条件断言 git toplevel」的互斥表述（契约面之一）
---

**优先级**: P1 | **来源**: 父稿面 A 段 2（前置已归档）+ metis 1 轮 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 让 canonical-root capability spec 与已落地的契约对齐 —— 消除「无条件断言 git toplevel」的互斥表述（契约面之一）

**delta**: modified consolidate-resolve-project-root-helpers

**语义要求**: contract-file-defines-4-invariants | modifies: consolidate-resolve-project-root-helpers `_lib/_resolve_project_root_contract.yaml` SHALL define 4 invariants for the project_root resolvers: invariant_env_override (non-empty `RDDF_PROJECT_ROOT` wins); invariant_git_probe (in a git repo ⇒ the canonical project root: main repo root for a main repo or a linked worktree, submodule's own root in a submodule); invariant_cwd_fallback (outside a git repo ⇒ cwd as-is); invariant_function_signature (bash echoes, Python returns `str`). | contract file exists and is valid YAML | reading `_lib/_resolve_project_root_contract.yaml` | the file SHALL be well-formed YAML, parseable via `yaml.safe_load`; the file SHALL define all 4 invariants with `id`, `semantics`, `applies_to` keys; the file SHALL reference ADR-0033 for git probe behavior ;; bash-helper-satisfies-contract | modifies: consolidate-resolve-project-root-helpers `skills/_lib/orchestrator_entry.sh::_resolve_project_root` SHALL satisfy all 4 contract invariants and SHALL resolve the same project root as the Python implementations in every context, including a linked worktree. | bash helper returns git toplevel | `RDDF_PROJECT_ROOT` env var is unset and cwd is inside a git repo, including a linked worktree | the helper SHALL return the canonical project root — the main repo root for a main repo AND for a linked worktree, and the submodule's own working tree root inside a submodule (not the raw `git rev-parse --show-toplevel` output) ;; python-wrapper-satisfies-contract | modifies: consolidate-resolve-project-root-helpers `skills._lib._python_resolve_project_root.resolve_project_root` SHALL satisfy all 4 contract invariants, behaving identically to the bash helper and the CLI dispatcher, and SHALL return the canonical project root. | python wrapper returns git toplevel (in git repo) | `RDDF_PROJECT_ROOT` env var is unset and cwd is inside a git repo | the wrapper SHALL delegate to `_lib.cli.__main__.resolve_project_root()` and return the canonical project root — the main repo root for a main repo AND for a linked worktree, and the submodule's own root inside a submodule ;; python-cli-satisfies-contract | modifies: consolidate-resolve-project-root-helpers `_lib.cli.__main__.resolve_project_root` (per ADR-0033) SHALL satisfy all 4 contract invariants, with one documented exception: invariant_env_override is NOT supported by default in the CLI layer. Its git probe SHALL return the canonical project root. | python CLI returns git toplevel | `RDDF_PROJECT_ROOT` env var is unset and cwd is inside a git repo | `_lib.cli.__main__.resolve_project_root()` SHALL return the canonical project root — the main repo root for a main repo AND for a linked worktree, and the submodule's own root inside a submodule

## 架构依据

`fix-worktree-root-resolver-contract`（2026-11-29 归档）已把**代码与契约**对齐到 canonical root：
bash helper（两份逐字节相同副本）补齐 submodule 优先 + `--git-common-dir` 三分支；
`_lib/_resolve_project_root_contract.yaml` 的 `invariant_git_probe` 改写为按上下文表述。

但**已归档的 capability spec 仍在断言旧语义**（本稿要改的就是这一份，另一份由姊妹稿
`fix-canonical-root-wrapper-spec` 承接）：

| 位置 | 现有断言 |
|---|---|
| `contract-file-defines-4-invariants` 正文 | 「invariant_git_probe: … return git toplevel (submodule-aware per ADR-0033)」 |
| scenario `bash helper returns git toplevel` | 「SHALL return `git rev-parse --show-toplevel` output (submodule-aware per ADR-0033)」 |
| scenario `python wrapper returns git toplevel (in git repo)` | 「…which returns git toplevel」 |
| scenario `python CLI returns git toplevel` | 「SHALL return git toplevel」 |

⇒ 这份 spec 与**同一仓里已落地的契约与实现**互斥，而 `openspec validate` **不报**（它不比对 spec 与代码）。

**顺带修正（记账在案）**：旧正文指向 `skills/_lib/_resolve_project_root_contract.yaml` —— 那是**3 行的兼容指针**
（`skills/_lib/README.md:229-230` 与 `skills/_lib/INDEX.md:15` 都声明 canonical 在 `_lib/`）⇒ 新正文指 canonical 路径。

## 决策

### D-1 场景**标题**保留，只改正文与 THEN

`spec-delta-generator-fidelity::spec-delta-modified-target` 的守恒规则按**场景名**键控：
MODIFIED 块必须含 main spec 的全部既有场景。⇒

- **同名场景用作者版本替换** ⇒ 合法；
- **给场景改名** ⇒ 旧场景名不在作者集合里 ⇒ 旧场景被**逐字保留** + 作者的新场景被追加
  ⇒ **两条同名/异名场景并存且 THEN 矛盾**，而 `openspec validate` 仍报 valid
  ⇒ 这正是 `fix-commit-gate-generator-fake-green` 修掉的 **D 形** ⇒ **禁止**。

⇒ 场景**标题**里仍带 `toplevel`（`bash helper returns git toplevel` 等）—— 守恒规则的代价。
**取舍结论**：标题留旧名 **优于** 留矛盾正文。将来 openspec 支持场景改名（或放宽守恒守卫）后再另案清理。

### D-2 载体是**单行** ⇒ `modifies:` 需要一次文档化变换

`generate_full_proposal.py` 的载体形态是单行 `|` 分隔（`.+?` 不跨行）⇒ `modifies: <cap>` 只能与正文**同行**。
而 CI 会跑 `python3 skills/_lib/validate_delta_targets.py <change>`（`.github/workflows/test.yml:146`），
它从 MODIFIED requirement body 的**前 5 行**里找 `modifies: <cap>` / `target: <cap>`，找不到就**回落成 change 自己的名字**
⇒ 目标 capability 判为不存在 ⇒ **CI 红**。

⇒ 生成后做一次**文档化的机械变换**：把 `modifies: <cap>` 拆成**独立行**（与仓内既有 7 处写法一致，
如 `openspec/specs/post-archive-cleanup-hook/spec.md:13`）⇒ 既过 CI，spec 版式也与全仓一致。

## 范围

**In Scope**：

1. `consolidate-resolve-project-root-helpers` 的 **4 个 requirement** 正文（载体在本稿）+ **4 个场景块**：
   - `contract file exists and is valid YAML`（载体必填 scenario ⇒ **会被重写**：原 3 条 `- **AND**` 行被压成一条 THEN）；
   - `bash helper returns git toplevel` / `python wrapper returns git toplevel (in git repo)` / `python CLI returns git toplevel`
     （3 个含旧措辞的场景被**同名替换**）。
   ⇒ 其余既有场景（`contract version field for evolution` / `bash helper returns env override` /
   `bash helper returns cwd as fallback` / `python wrapper returns env override` /
   `python wrapper returns cwd fallback (non-git)` / `python CLI returns cwd fallback`）**逐字保留**；
2. **常驻漂移守卫**：把两份主 spec 加进 `tests/unit/test_resolve_project_root_toplevel_allowlist.py` 的 TARGETS
   ⇒ 判据从「一次性检查」变成**常驻 pytest**（下一轮漂移也能被发现）；
3. 归档后的**收口 commit**（本仓 `git.openspec_tracked=false` ⇒ 归档流程**不提交** `openspec/specs/**`）。

**Out of Scope**：

- 不改任何**代码**（canonical-root 契约与实现已由 `fix-worktree-root-resolver-contract` 落地）；
- 不改场景**标题**（D-1）；
- 不动 delta 生成器、不改 `openspec validate` 语义；
- 不改另一份 capability（`add-skill-layer-resolve-project-root-helper`）⇒ **姊妹稿** `fix-canonical-root-wrapper-spec`；
- 不写 `## Purpose`（全仓 150/165 份 spec 都是 `TBD - created by archiving …` 占位，
  已有结论「逐份写实无法机械替换 ⇒ 独立立项」，见 `.rddf/reviews/spec-residue-remaining-forms-2026-11-21.md`）。

## 关键场景

1. 归档后该 capability 的 3 个含旧措辞的场景不再断言 toplevel ⇒ 与实现一致。
2. 既有场景**有序列表**逐条不变（只改正文/THEN），且**不追加**新场景。
3. 归档前 change-local delta 过**同一判据**（fail-fast，不等归档 abort 才发现）。
4. CI 的 `validate_delta_targets.py` 对本 change **exit 0**（`modifies:` 生效）。
5. very-long 冻结清单按预期 **-1**（本 capability 的 `requirements[0]` 压到阈值内 ⇒ 消失）。

## 技术约束

- **AC1 的判据必须 token 级**（短语表会漏：`SHALL return the git toplevel as the project root` 带 the，
  任何短语枚举都覆盖不到）⇒ 用 allowlist 规则（每处 `toplevel` 必须命中登记项；`#### Scenario:` 标题行豁免）；
- requirement 正文（含 `modifies:` 行）**≤ 500 字符**（openspec 的 very-long 阈值；实测 `modifies:` 行**计入**）；
- 正文里的 `modifies:` 与 `|` 分隔符互斥 ⇒ 载体里不得出现 `|`；
- delta 落点目录名必须**精确等于** capability 名（拼错 ⇒ openspec 会**新建**一个 capability）；
- 生成后的 `modifies:` 拆行变换必须是**机械且可复现**的（脚本化，不手改）；
- 归档失败 ⇒ `git restore openspec/specs/` 回滚（本仓 specs 已 tracked）。

## 验收标准

- [ ] **AC1（token 级 allowlist · 常驻）** `tests/unit/test_resolve_project_root_toplevel_allowlist.py` 的 TARGETS
      加入本 capability 的主 spec；规则 = **除 `#### Scenario:` 标题行外**，每处 `toplevel` 必须命中登记 allowlist
      （本 change 的唯一合法项 = 否定式「not the raw `git rev-parse --show-toplevel` output」）；
      ⇒ 修复前红（现状有 4 处未登记命中）、修复后绿；
- [ ] **AC2（场景守恒 · 可判形式）** 每个 requirement 内 `#### Scenario:` 标题的**有序列表**与归档前**逐条相同**
      （条数 + 顺序），且 delta 块内**未追加**新场景；
- [ ] **AC3（归档前 fail-fast）** change-local delta 过 AC1 的同一判据 **且**
      `python3 _lib/validate_delta_targets.py <change>` ⇒ **exit 0**；
- [ ] **AC4（同义 · 可判）** `contract-file-defines-4-invariants` 的正文里 4 个 invariant id
      （`invariant_env_override` / `invariant_git_probe` / `invariant_cwd_fallback` /
      `invariant_function_signature`）**各出现一次**（计数**限定在该 requirement 内** ——
      别的 requirement 提到 `invariant_env_override` 是合法的层例外说明），且三个分支关键词
      （canonical project root / main repo root / submodule）**齐备**；
- [ ] **AC5（very-long 按预期 -1）** 该 capability 的 `requirements[0]` 从 `FROZEN_VERY_LONG` **消失**
      ⇒ `FROZEN_TOTAL` 62→61、冻结清单同步更新（**不是**「零增量」：本次是**减**）；
- [ ] **AC6（结构不倒退 + 范围门）** `test_spec_requirement_form.py` 全仓形态扫描仍绿；
      `git diff --stat openspec/specs/**` **恰为 1 个文件**，且改动只落在 4 个 requirement 正文 + 4 个场景块；
- [ ] **AC7（归档后收口 commit）** `git status --short openspec/specs/` **为空**，且有一条提交信息含该 spec 路径
      （本仓 `git.openspec_tracked=false` ⇒ 归档流程不提交，必须显式收口）；
- [ ] **AC8（门）** 语料快照已刷新且本 improvement **已入库**（`git add`）；`openspec validate --all` ⇒ 0 failed；
      `pytest tests/unit/` 全绿；`./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 该 capability spec 的 git-probe 语义与**已落地的契约与实现**一致（canonical root 三分支）。
- MUST: 场景守恒（既有场景名的有序列表逐条不变、不追加新场景）。
- MUST: 漂移判据**常驻**（allowlist pytest 覆盖主 spec）⇒ 下一次漂移能被发现。
- MUST NOT: 改名场景（会破坏守恒并留下两条矛盾场景）；不得手写 delta；不得跳过归档后的收口提交。

## Impact

| 面 | 影响 |
|---|---|
| `openspec/specs/consolidate-resolve-project-root-helpers/spec.md` | 4 个 requirement 正文 + 4 个场景块 |
| `tests/unit/test_resolve_project_root_toplevel_allowlist.py` | TARGETS 加入主 spec（常驻漂移守卫） |
| `tests/unit/test_spec_requirement_length.py` | `FROZEN_TOTAL` 62→61、`FROZEN_VERY_LONG` 删 1 条 |
| `tests/fixtures/proposals_corpus_snapshot.json` | 本 improvement 入库 ⇒ 语料快照刷新 |
| `.rddf/reviews/<change>-verify.md` | 复现证据落点（`openspec/changes/**` 不落 git ⇒ 证据必须落 tracked 面） |

## 边界

- **归档失败/半写** ⇒ `git restore openspec/specs/` 回滚（本仓 specs 已 tracked）；
- **两份 delta 同时归档时的部分应用**（一个失败、另一个已落盘）⇒ 由姊妹稿各自独立归档隔离；
- **主 spec 被别的 change 同时改** ⇒ 归档前确认该 capability 未被其它 change 的 delta 覆盖；
- **delta 落点目录名拼错** ⇒ openspec 可能**新建** capability ⇒ AC3 的 fail-fast 覆盖（落点目录必须精确匹配）；
- **全局安装面**：`skills/_lib/…` 在全局安装布局下才是用户看得见的路径，canonical `_lib/…` 只存在于源码仓
  ⇒ spec 文本同时给出两个路径（canonical + 兼容指针），并在 README 已有说明处交叉引用；
- **载体单行限制**：正文与 `modifies:` 同行 ⇒ 靠 D-2 的机械变换拆行；「载体支持多行 body」是**另一个 case**；
- **`## Purpose` 仍是占位符**：全仓债（150/165），独立立项，不在本 change。
