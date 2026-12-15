---
优先级: P2
来源: 2026-12-14 在用 spoke 仓（HydraForge）实测 —— review-debt 恒定 2 条，指向该仓自己的治理工具 `tools/docs_drift_audit.py`（一个**扫描
  TODO 标记**的检查器，源码里必然写着这些词）；spoke 无法把它登记进上游的私有清单 `_VOCABULARY_FILES`，唯一本地解是把自己的工具源码改花（更糟）
阶段: phase-4
分类: core-impl
类型: feature
主题: rdd-workflow
依赖: 无（新增 per-repo 配置，默认行为不变）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（落点改为 .rddf/review-debt-exemptions.txt，与 .rddf/config 冲突已解）· metis 真审查 1 轮）"
---

**优先级**: P2 | **来源**: 2026-12-14 spoke 仓实测（2 条误报，命中该仓自己的检查器源码） | **阶段**: phase-4 | **分类**: core-impl | **类型**: feature

**主题**: review-debt 的豁免清单只存在于上游源码（`_VOCABULARY_FILES`）⇒ spoke 的「按设计含标记」文件无法登记

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M5-1 **落点冲突（阻断级）** | `.rddf/config/**` 被 `docs/architecture/agent-role-alignment.md:57,111` 定为「**外部工具**（消费方私有配置，**rdd 不读不写不校验**）」，`RDFF_LAYOUT` 的 `config` 条目 `read_by/write_by = external-tool`，且 `tests/unit/test_skill_role_declarations.py:65` 断言**没有任何 skill owns** `.rddf/config*` ⇒ 草稿让 rdd **读取** `.rddf/config/review-debt-allowlist.txt` 与文档 + 测试正面冲突 | **采纳（改落点）**：清单落到**顶层** `.rddf/review-debt-exemptions.txt`（与 `deferral-exemptions.txt` 同款形态：`write_by=agent`、`required_when=never`、`class=committed`、`severity=INFO`）⇒ **同步登记进 `RDFF_LAYOUT`**（否则它自己就是一条 `layout.unregistered`）。⚠ 若实施期需要**目录前缀**语义（而非整行精确路径）⇒ 改走 `.rddf/project.yaml` 的 `doctor.review_debt.allowlist`（读法照抄 `v4_residue_check.py:229-250` 的 `doctor:` 命名空间），**不得**回退到 `.rddf/config/` |
| M5-2 **隐藏意图（性质跃迁）** | 真正要的不是「开关」也不是「清单搬家」，而是「**一条可审计的豁免通道**」；标题里的 "vocabulary-config" 与实质（per-repo 豁免面）名不副实 | **采纳**：Capabilities 改写为「**可审计的 per-repo 豁免面**（每条登记有理由、可被 stale 自检发现）」；标题保留（改名会破坏台账链接），但副标题点明实质 |
| M5-3 **行尾注释的既有语义未写清** | `_lib/deferral_registration.py:115-120` 的 `load_exemptions` 只 `.strip()` 并跳过 `#` 开头行，**不剥行尾注释** ⇒ `path  # reason` 会被当成**整个字符串**当作路径 ⇒ 既不匹配该文件，**又**会被 stale 自检报「可清理」 | **采纳**：What Changes 显式写明这条语义；AC-4 改为「`path  # reason` **既**不排除该文件、**又**出现在 stale 列表里」 |
| M5-4 **AC 恒真** | AC-2「无清单 ⇒ finding 集合逐条相同」在「什么都没改」时也绿 | **采纳**：AC-2 改为「按 `(file, line)` **集合**比对改动前后的 findings」；AC-1 补「另一未登记的同类文件仍报」的正向对照 |
| M5-5 **AC-3 需拆两条** | 「条目失效」混了「文件不存在」与「文件存在但已无标记」两种情形 | **采纳**：AC-3 拆两条，各自断言 severity + category + `file` 指向**清单文件**（对齐 `deferral_registration_check.py:65-75` 的形态） |
| M5-6 **与 #7 的机制边界必须定序** | 内置跳过（`_SKIP_TOP_DIRS`）与 allowlist 谁优先？被 patch 过的 vendor 里的真 TODO 怎么办？ | **采纳**：定序写进 Capabilities + Impact：**内置跳过 > allowlist > 扫描**；allowlist **不能**把 vendor 加回来；若要 opt-in 回来需显式开关（**另案（backlog：review-debt-vendor-scan-opt-in）**） |
| M5-7 **路径规范化边界** | 相对路径分隔符（Windows `\`）、`./tools/x.py`、绝对路径、`..` 穿越条目、符号链接文件、清单里写 `.rddf/` 前缀（天然不被扫，因 `_SKIP_TOP_DIRS` 含 `.rddf`） | **采纳**：前四项写入 design 的边界清单（fail-closed：非法条目 ⇒ 报「可清理」而非放行）；`.rddf/` 前缀条目天然不命中的事实写进 Capabilities |
| M5-8 **重复条目 / 与 `_VOCABULARY_FILES` 同时命中** | 清单是 list、源码常量是 dict ⇒ 去重语义未定 | **采纳**：写入 design（清单与源码常量**并集**去重，判定按「命中任一即豁免」） |

## Why

`skills/rdd-doctor/scripts/checks/review_debt_check.py` 扫 `.py/.sh/.bats` 里的裸 TODO/FIXME/HACK，并排除两类：`tests/**` 与硬编码字典

```python
_VOCABULARY_FILES = {
    "_lib/review_debt_checker.py": "defines _TODO_PATTERN",
    "_lib/hook_whitelist.py": "parses ticket references (TODO(<ticket>))",
    ...
}
```

语义上它是「文件里出现这些词是**设计使然**」的白名单，但**只能由上游维护**。spoke 仓里同类文件（例如 HydraForge 的 `tools/docs_drift_audit.py` —— 它就是用来找 TODO 标记的检查器，源码里必然出现这些词）无法登记 ⇒ 永久 2 条 WARNING。

用户能做的只有两种，各有一个坏处：

- 给自己的源码加 `TODO(XXX-123)` 式的**假 ticket** ⇒ 用假凭据骗过检查器（比误报更糟）；
- 改写成 `T-ODO` / 字符串拼接 ⇒ 同样是在躲 grep（且降低可读性）。

该 category 的 docstring 已经承认过同类形态（「一个 100% 噪声的诊断会被忽略」），只是当时把豁免做成了源码常量而不是项目级配置。

## What Changes

1. 新增 per-repo 豁免文件 **`.rddf/review-debt-exemptions.txt`**（**顶层**，与既有 `deferral-exemptions.txt` 同款形态；⚠ **不是** `.rddf/config/…` —— 该目录是「外部工具私有配置，rdd 不读不写不校验」区，见 Impact 的落点约束），并**同步登记进 `RDFF_LAYOUT`**（`write_by=("agent",)`、`read_by=("rdd",)`、`required_when="never"`、`class="committed"`、`severity="INFO"`）。
   - 格式规则（照抄既有 `load_exemptions` 语义，**不发明新格式**）：① **整行 = 相对路径**（不做目录前缀、不做 glob）；② `#` 开头的整行是注释；③ ⚠ **行尾注释不剥离** ⇒ `path  # reason` 会被当成**整个字符串**当作路径 ⇒ 既不匹配该文件，又会被 stale 自检报「可清理」（理由请写在**上一行**的独立注释里）。
2. `review_debt_check.run()` 读该文件并跳过命中的路径；**文件不存在时行为与今天完全一致**（不是「默认全豁免」）。
3. 与 deferral 豁免同款防腐化：文件里登记的条目若已不再产生 finding ⇒ 报「**可清理**」（避免清单腐烂成静默忽略）。
4. 新增单测：① 无清单 ⇒ 行为不变（集合比对）；② 命中清单 ⇒ 该文件不报、**未登记的同类文件仍报**；③ 过期条目（文件不存在 / 文件无标记）⇒ 报「可清理」；④ 非法条目（绝对路径 / `..` / Windows 分隔符）⇒ 不放行。

## 验收标准

- [ ] **AC-1（豁免生效 + 正向对照）** 临时项目：`tools/lint_x.py` 含裸 TODO + 清单登记该路径 ⇒ review-debt **零** finding；**同一项目里另一个未登记的含裸 TODO 文件（`tools/lint_y.py`）仍报** ⇒ 证明是按条目而非全局。**先红后绿**。
- [ ] **AC-2（默认不变，集合比对）** 无 `.rddf/review-debt-exemptions.txt` ⇒ 改动前后的 findings 按 `(file, line)` **集合**相等（⚠ 不是「逐条相同」这种无对象的说法——它在「什么都没改」时也恒真）。
- [ ] **AC-3（防腐化，拆两条）** ① 清单登记的文件**不存在** ⇒ 产出一条「可清理」finding；② 文件**存在但已无裸标记** ⇒ 同样产出一条「可清理」finding。两条的 severity + category 与 `deferral-registration` 的 stale exemption 同语义，且 `file` 指向**清单文件**（不是被豁免的那个文件）。
- [ ] **AC-4（格式约束，含既有语义）** 清单行 `path  # reason` ⇒ **既**不排除该文件（`path` 整行含注释 ⇒ 不匹配），**又**出现在 stale（可清理）列表里 —— 这是既有 `load_exemptions`（`_lib/deferral_registration.py:115-120`：只 `strip()`、跳过 `#` 开头行、**不剥行尾注释**）的真实语义，必须写出来以免实现与 AC 分叉。
- [ ] **AC-5（非法条目 fail-closed）** 清单含绝对路径 / `..` 穿越 / Windows 分隔符 ⇒ **不放行**（报「可清理」，不豁免任何文件）。

## Capabilities

- **doctor 侧**：review-debt 的豁免面从「上游源码常量」扩展为「上游常量 + **可审计的项目级清单**」（每条登记有理由、可被 stale 自检发现）；spoke 不必再伪造凭据或躲 grep。
- **不改**：`_TODO_PATTERN`、`tests/**` 豁免、finding 的 severity 与 category 名、`_VOCABULARY_FILES` 本身。
- **与内置跳过的定序**：**内置跳过（`_SKIP_TOP_DIRS`）> 清单豁免 > 扫描** ⇒ 清单**不能**把 vendor 目录加回扫描面（见 `fix-doctor-review-debt-vendor-skip`）；清单里写 `.rddf/` 前缀的条目天然不命中（`_SKIP_TOP_DIRS` 含 `.rddf`）。

## Impact

- **行为面**：登记了条目的 spoke 少 N 条 WARNING（HydraForge 实测 169 → 167 若登记那两行）；未配置的仓零变化。
- **风险**：清单变成「静默忽略」的入口 ⇒ AC-3 的「可清理」+ AC-4/AC-5 的格式与 fail-closed 约束 + 默认不启用，三道闸。
- **落点约束（2026-12-14 planner 复核 / metis M5-1）**：清单落 `.rddf/review-debt-exemptions.txt`（**顶层**，同 `deferral-exemptions.txt` 形态）⇒ **不得**用 `.rddf/config/**`（该目录被定为「rdd 不读不写不校验」的外部工具区）；新增顶层条目须**同步登记进 `RDFF_LAYOUT`**，否则它自己就是一条 `layout.unregistered`。
- **不在本提案**：把 C++/头文件纳入扫描面（`_SCAN_EXTENSIONS` 扩 `.cpp/.h` 需要处理注释语法与误报面，属独立提案）；**目录前缀**语义（整行精确路径不够用时的替代落点是 `project.yaml` 的 `doctor.review_debt.allowlist`，见 metis M5-1）。
- **回滚**：新增文件 + 一个 check 的读配置逻辑，回退即回到常量白名单。
