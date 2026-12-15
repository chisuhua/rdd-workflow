---
优先级: P2
来源: 2026-12-14 追踪 planner→arch 反馈通道时实测 —— `planner_feedback.py` 的 docstring 引用 `_lib/schemas/planner_feedback_schema.json`，该文件并不存在；且畸形条目会被静默跳过、
  列表与 summary 计数不一致而无人发现（doctor 28 个 category 无一覆盖该文件）。 oracle 第 1 轮后并入「4 处生命周期命令无守卫的
  FeedbackEntry 构造」
阶段: phase-3
分类: governance
类型: feature
主题: 流程定制层
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-15 · planner 批次审查通过 + oracle/metis 各 1 轮 · D1 已裁决（planner VALID_KINDS 增 ac-fail）· rdd-builder P0 approve → openspec change 立项，P1.5 mode=worktree）"
roadmap_ref:
  project_id: 流程定制层
  phase: phase-3
---

**优先级**: P2 | **来源**: 2026-12-14 通道追踪实测 | **阶段**: phase-3 | **分类**: governance | **类型**: feature

**主题**: `.planner-feedback.json` 声称有 schema 契约但文件不存在，也没有任何诊断面 —— 畸形条目会静默消失于计数，或让 4 个生命周期命令直接 traceback

## oracle 审查（第 1 轮 · 含量调整后采纳）

| # | oracle finding（planner 已回源码复核） | 处置 |
|---|---|---|
| O2-1 | **AC-6 恒真**：`aggregate_findings(category="<不存在>")` 直接返回 `([], [])`（`skills/rdd-doctor/scripts/doctor_main.py:134-135`，被 `tests/unit/test_doctor_main.py::test_aggregate_no_category_no_match_returns_empty` 锁住）⇒ 「本仓 0 findings」今天跑同一条命令就成立 | **采纳**：AC-6 补 `categories_checked == ["planner-feedback"]`（证明真跑到而非空匹配） |
| O2-2 | 4 处生命周期命令用 `[FeedbackEntry(**e) for e in ...]` **无 try/except**（`_lib/planner_feedback.py:196` / `:216` / `:236` / `:251`）⇒ 一条畸形条目让 `--acknowledge` / `--resolve` / `--dismiss` / `--prune-resolved` **全部 traceback**（#4 的 `--prune-stale` 若复制该写法也只是各自绕开，没修共同原因） | **采纳**：并入本提案（同一文件同一类缺陷），收敛到带计数的 `_safe_summary()`；新增 AC-8 |
| O2-3 | 新 category 不得进任何 gate：`_GATES` 显式列举（`doctor_main.py:72-102`），新 category 不在 structural / advisory 任一 gate 里 ⇒ 今天 CI 不会跑到它。反过来说**不要**加进 `structural` | **采纳**：Impact 写明「不进任何 gate（不是进 advisory gate）」并给出理由 |
| O2-4 | 优先级偏低 | **采纳**：P3 → **P2**（它是另外三份的观察面前置） |


## Why

1. **声称的契约文件不存在**：`_lib/planner_feedback.py:8` 的模块 docstring 写

   ```
   Schema: planner-feedback-v1 (see _lib/schemas/planner_feedback_schema.json)
   ```

   而 `_lib/schemas/` 下只有 `planner_handoff_schema.json` / `planner_state_schema.json` —— **没有** `planner_feedback_schema.json`。实际结构只活在代码里（`_empty_schema()` `:256-272` + `FeedbackEntry` dataclass `:50-73`）⇒ 其它语言 / 其它仓 / 未来的重构都没有机读契约可对照。

2. **读路径不校验，畸形条目静默掉出统计**：`read_planner_feedback()`（`:168-173`）只做 `json.load`；`compute_planner_feedback()` 里构造条目是

   ```python
   for e in merged:
       try:
           summary_entries.append(FeedbackEntry(**e))
       except (TypeError, ValueError):
           continue          # ← 静默
   ```

   （`:595-600`）⇒ 缺字段 / 多键 / 枚举越界的条目**留在 `feedbacks` 列表里**，但**不进 `summary`** ⇒ `rddf arch status`（读 summary）与 `rddf arch feedback`（读列表）**显示不一致**，且没有任何诊断能发现。

   这不是假想：`_lib/builder_feedback_router.py::_append_to_planner_feedback`（`:37-58`）写出的条目就长这样 —— 缺 `fingerprint` / `computed_from` / `created_at` / `theme` / `related_adr_ids`，多一个 dataclass 不认的 `from_builder` 键，并把 `summary.open_info += 1` 当作更新。一旦那条通道被接线（见 `wire-builder-acfail-routing-to-planner-feedback`），**这个不一致立即成为现实**。

3. **无诊断面**：`skills/rdd-doctor/scripts/doctor_main.py:24-54` 的 **29** 个 category（实测 `_CHECKERS` 29 项、`checks/*.py` 29 个）里，没有任何一个覆盖 `.rddf/state/.planner-feedback.json`。`.arch-handoff.json` 也没有（`arch-audit` 只审 ADR 文档）。

4. **损坏文件会被静默抹平（比上面三条都严重）**：`read_planner_feedback_unlocked`（`:149-153`）对 `JSONDecodeError` / `OSError` **直接返回空 schema**；`recompute_planner_feedback`（`:357-376`）拿它当 `prior` 再写回 ⇒ **整份文件被覆盖**。本仓即 221 条全没。而 doctor 的 S1~S3 若也经 `read_planner_feedback`，同样只会看到「空文件」⇒ **永远发现不了损坏**。缺一个「读失败即 CRITICAL + 拒绝覆写」的分支。

## What Changes

1. **新增 `_lib/schemas/planner_feedback_schema.json`**（draft-07，与 `planner_state_schema.json` 同风格）：
   - 顶层 `required` = **compute 与 router-bootstrap 的共同键交集** = `{schema, version, owner, feedbacks, summary}`（compute 写 11 键，`_lib/builder_feedback_router.py:37-43` 的 bootstrap 只写这 5 键；全 required 会让 bootstrap 形态报 6 条 missing）；顶层 `additionalProperties: true`（保前向兼容，代价见 Impact）
   - `feedbacks.items.required` = `FeedbackEntry` 的**无默认值**字段集（18 个：`feedback_id` … `computed_from`）；`stale` / `reopened_count` / `advisory_warning` 有默认 ⇒ 不 required
   - `feedbacks.items.additionalProperties: false` —— 「多键」正是要抓的形态（现存 221 条实测**零**额外键，见 AC-1；router 的 `from_builder` 会被它抓住）
   - `computed_from.required` = `{state_revision, arch_handoff_revision}`（`codebase_commit` / `adr_fingerprint` 可选：ADR-0066 D3 对缺 `adr_fingerprint` 的老条目有回落语义）
   - `kind` / `severity` / `status` 用 `enum`，取值**从代码常量生成**（`VALID_KINDS` / `VALID_SEVERITIES` / `VALID_STATUSES`），不另抄字面量（见 AC-2）

2. **新增 doctor category `planner-feedback`**：
   - `skills/rdd-doctor/scripts/checks/planner_feedback_check.py`
   - `skills/rdd-doctor/scripts/doctor_main.py::_CHECKERS` 加一项
   - ⚠ 既有守卫 `tests/unit/test_doctor_main.py::test_checkers_dict_has_one_entry_per_check_file` 强制 `_CHECKERS` 与 `checks/` 目录 **1:1** ⇒ 两边必须同批加（这是既有约束，不是本提案新增的）

3. 该 category 校验**三件**，各出独立 finding（都**不得**经 `read_planner_feedback()` —— 它对 `JSONDecodeError` 静默返回空 schema，会把损坏看成「空文件」）：
   - **S0 损坏**（新增，优先级最高）：显式 `json.load` 抛 `JSONDecodeError` / `OSError` ⇒ **CRITICAL**，`suggested_action` 指向备份恢复。⚠ 比 S1~S3 都严重，见 Why #4
   - **S1 结构**：条目不能构造 `FeedbackEntry`（缺字段 / 多键 / 枚举越界）⇒ WARNING，message 带该条 `feedback_id`；超过 10 条时聚合（列前 10、报真实总数）
   - **S2 一致性**：`summary` 的计数与 `feedbacks` 实测分组**不一致** ⇒ WARNING（分别报 summary 侧与实测侧的数字）
   - **S3 契约**（降级）：schema 文件存在 + 顶层 `schema == "planner-feedback-v1"`；类型 / 嵌套校验交给 S1（dataclass 构造已覆盖枚举与键集，第三条 finding 只会与 S1 重复）
   - 文件不存在 / 空壳 ⇒ **不报**（新仓正常形态）

4. **收敛 4 处无守卫的 `FeedbackEntry` 构造（O2-2）**：`_lib/planner_feedback.py:196` / `:216` / `:236` / `:251` 的 `compute_summary([FeedbackEntry(**e) for e in ...])` 统一改走 `_safe_summary(entries) -> tuple[dict, int]`：跳过不可构造条目并返回跳过数，4 个命令在跳过数 > 0 时向 stderr 打一行 `⚠ skipped N unparseable feedback entr(ies)`。
   - 只改「构造 + 计数」这一层，**不改** `acknowledge/resolve/dismiss/prune` 的迁移语义（补的条目仍原样保留，不是删掉）。
   - 在锁内调用时只用 `_*_unlocked` 变体（`FileLock` 是 flock、**不可重入**，`:159-161` / `:479-481` 明写；锁内调公共 read/write 会自锁 10s 后 `TimeoutError`）。

5. **损坏文件不得被静默覆盖（数据保全，与 #3 的 S0 配套）**：`compute_planner_feedback` 的 `prior` 来自 `read_planner_feedback`（`:149-153` 吞 `JSONDecodeError` 返回空 schema）⇒ `recompute_planner_feedback` 会拿空 prior 覆写**整份文件**（本仓 221 条）。改为：recompute 前显式 `json.load` 一次，损坏 ⇒ **拒绝写** + stderr 报错 + 非 0 退出，要求人工先备份再修。

6. **修正保留规则（D2）**：`_lib/planner_feedback.py:592-594` 只保留 `resolved` / `dismissed` ⇒ 外部追加且 `status=open` 的条目**下一轮 recompute 被删**。改为「本轮未产出、且 `fingerprint` 不在本轮集合的条目**一律保留**」。
   - 依据：ADR-0043 §5 已把「builder 的 `ac-fail` 路由进 `.planner-feedback.json`」写成既定契约 ⇒ 现实现与之矛盾，按 **bug** 修（不是新决策）。
   - 独立于 `wire-builder-acfail-routing-*` 的 D1（词表）：可用现有 `kind=unmapped_proposal` 的外部条目验证（AC-9）。

7. **`--recompute` 改为单临界区（E3）**：`_lib/cli/planner_cmd.py:255-258` 现在是 `compute_planner_feedback()` + `write_planner_feedback()` **两次独立加锁**（与 `recompute_planner_feedback` 的注释正相反）⇒ 与 hook 侧并发会丢写。改为直接调 `recompute_planner_feedback(project_root)`（`_lib/planner_feedback.py:357-376`，单锁 read→compute→write）。

## 否决的备选（Rejected alternatives）

- **R1：用 `FeedbackEntry` 反射自动生成 schema**。否决：dataclass 反射无法区分「必填」与「有默认值」（`Optional[str]` 既有必填字段也有可选字段），生成的 required 集必错；且既有 schema 全是手写 JSON + 注释，混入生成物会让两套源并存。
- **R2：把校验塞进 `read_planner_feedback()` 抛异常**。否决：会让一个畸形条目炸掉整个读路径（现状是「读得到、计数少」）⇒ 诊断必须只读不改读语义。
- **R3：复用既有 `state` category（`state_schema_check.py`）**。否决（暂时）：`state` 的语义看起来正对（按 `_lib/schemas/*.json` 校验 `.rddf/state/*.json`），但它当前有 3 条 permanent 误报尚未修（`fix-doctor-state-schema-root` 待实施），且「每 category 一个 check 文件」的 1:1 结构会让塞进去变成一个文件两套语义。是否合并待那条落地后重评 —— **另案（backlog：planner-feedback-into-state-category）**。
- **R4：让 `_safe_summary` 静默跳过（不打 stderr）**。否决：跳过数本身就是诊断信号，静默跳过等于把「有畸形条目」这件事重新藏起来（与本提案目的相反）。


## 验收标准

- [ ] **AC-1（schema 存在且接受现状）** `_lib/schemas/planner_feedback_schema.json` 存在；`jsonschema.validate` 接受**当前** `.planner-feedback.json`（221 条）**零错误**。
- [ ] **AC-2（scheme 与 dataclass 不漂移）** 单测断言：schema 的 `feedbacks.items.required` 集合 **==** `{f.name for f in dataclasses.fields(FeedbackEntry) if f.default is MISSING and f.default_factory is MISSING}`；`kind`/`severity`/`status` 三个 `enum` 集合 **==** `VALID_KINDS` / `VALID_SEVERITIES` / `VALID_STATUSES`。⚠ 这条防「手写 schema 与 dataclass 各自演化」，是本提案唯一的长期守卫。
- [ ] **AC-3（S2 判别力）** fixture：把一条 entry 的 `status` 从 `open` 改 `resolved` 而**不改 summary** ⇒ 报 1 条 S2 finding，message 同时含 summary 侧与实测侧数字；改回 ⇒ 0 条。
- [ ] **AC-4（S1 判别力，按 check id 断言）** fixture：插入一条复刻 `route_feedback` 写入形态的条目（带 `from_builder` 多余键、缺 `fingerprint`）⇒ **恰 1 条 S1 finding**（按 check id 断言，不写总条数 —— `additionalProperties: false` 同时会让 S3 命中，总条数会随 S3 策略变化）；message 含该 `feedback_id`。另断言：`items.additionalProperties: false` 成立（同一 fixture 用 `jsonschema.validate` 直接验证也报该键）。
- [ ] **AC-5（结构守卫绿）** `tests/unit/test_doctor_main.py` 的两个结构测试（`test_category_names_constant_matches_disk` / `test_checkers_dict_has_one_entry_per_check_file`）通过（`_CHECKERS` 由 **29 → 30**）；`rddf doctor --category planner-feedback` **退出码 0**。⚠ **不得**写 `rddf doctor --list-categories` —— 该 flag 不存在（`doctor_main.py:234-241` 只有 `--json/--category/--check/--quiet/--gate/--version`）。
- [ ] **AC-6（本仓零新增，且证明真跑到）** 在本仓跑 `aggregate_findings(category="planner-feedback")` ⇒ **0 CRITICAL / 0 WARNING**，且 **`categories_checked == ["planner-feedback"]`**（O2-1：不加这条则「category 不存在 ⇒ 空匹配 ⇒ 0 findings」也满足，属恒真）。当前 `summary` 与 221 条一致：`open_critical 150 + open_warning 71 = 221`；221 条实测**零**额外键、`computed_from` 四键齐全 ⇒ 顶层/条目 required 取交集不会误报。
- [ ] **AC-7（`_safe_summary` 判别力）** fixture 混入 1 条畸形条目后：① `rddf planner feedback --acknowledge <正常条目 id>` 退出码 0 且**正常条目被改状态**（改动前必定 traceback）；② stderr 含 `skipped 1`；③ 畸形条目**仍在文件里**；④ 跳过数为 0 时 **stderr 不出现 `skipped`**（防每命令刷屏）。
- [ ] **AC-8（S0 + 不覆盖，数据保全）** 把 `.planner-feedback.json` 截断成半截 JSON ⇒ ① `rddf doctor --category planner-feedback` 报 **1 条 CRITICAL**（check id = S0）；② `rddf planner feedback --recompute` **非 0 退出**且文件**字节不变**（改动前：会被空 schema 覆写、221 条只剩 0 条）。
- [ ] **AC-9（D2 保留规则，用现有 kind 验证）** fixture：往 `.planner-feedback.json` 追加一条 `kind=unmapped_proposal`、`status=open`、`fingerprint` 不在本轮产出集合的合法条目 ⇒ 跑 `rddf planner sync --apply`（触发 recompute）后该条目**仍在**且 `feedback_id` 不变。⚠ 改动前它会被删 —— 这条不需要 D1 裁决即可先做。
- [ ] **AC-10（并发 + 锁纪律）** 复用 `tests/unit/test_planner_feedback_lifecycle_atomic.py:133-139` 的 50 线程范式：`_safe_summary` 路径与 `prune` 并发跑 ⇒ 无异常、无条目丢失（总数守恒）；并静态断言新函数只用 `_lock_path` + `_*_unlocked` 变体（锁内不得调公共 read/write）。
- [ ] **AC-11（gate 守卫，把 Impact 的话变成机判）** 断言 `"planner-feedback"` **不在**任一 `_GATES[*]["categories"]` 里（`skills/rdd-doctor/scripts/doctor_main.py:72-102`）。同时记录一个已知行为差异：本地 `rddf doctor`（无参）会跑全量 category ⇒ 出现 WARNING 时本地 exit code 从 0 变 1，而 CI gate 不变 ⇒ **本地红/CI 绿**是**有意**的（诊断可见性优先），不是 bug。
- [ ] **AC-12（`--recompute` 单临界区）** 静态断言 `_lib/cli/planner_cmd.py` 的 `--recompute` 分支**只调** `recompute_planner_feedback`（不再出现 `compute_planner_feedback` + `write_planner_feedback` 两次加锁）；并发用例（AC-10 的 50 线程范式）下调用 `--recompute` 与 `sync --apply` 混合运行 ⇒ 条目总数守恒。
- [ ] **AC-13（判别力自证，本批**唯一**一处）** ① 删掉 check 文件 → AC-3 / AC-4 / AC-8 红；② 把 schema 的 `items.required` 删掉一个必填字段 → AC-2 红；③ 把 `_safe_summary` 还原成裸推导 → AC-7 红；④ 还原保留规则 → AC-9 红；⑤ 还原损坏检查 → AC-8 红；⑥ 把 `--recompute` 还原成两次加锁 → AC-12 红。⚠ 其余三份提案不再各写一条完整「判别力自证」，统一引本条。

## Capabilities

- 新增 `rddf doctor --category planner-feedback`（第 **30** 个 category，现 29）；`rddf doctor` 全量跑时自动纳入。
- `.planner-feedback.json` 首次有**机读契约**（其它语言可校验，重构可对照）；4 个生命周期命令对畸形条目**降级而非崩溃**；损坏文件不再被 recompute 静默抹平。
- 外部追加的 `open` 条目不再在 recompute 时被删（D2）—— 这是 `wire-builder-acfail-routing-*` 能成立的**前提**。
- **不改**：`FeedbackEntry` 字段集、`read_planner_feedback` 的读语义、`acknowledge/resolve/dismiss/prune` 的迁移语义、既有 29 个 category 的 finding 面、`rdd feedback add` 的写入面。

## Impact

- **正面**：畸形条目不再「静默掉出计数」；4 个生命周期命令不再因一条坏数据整体 traceback；损坏文件可被诊断且**拒绝被覆写**；`wire-builder-acfail-routing-*` 有了前置守卫与保留规则。
- **负面 / 风险**：schema 与 dataclass 双写（AC-2 锁集合相等，不锁类型细节）；顶层 `additionalProperties: true` 意味着**手工加的未知顶层键仍会被 compute 抹掉**（compute 返回固定键全集）—— 这是「前向兼容」与「数据丢失」的正面冲突，选择保留兼容（doctor 不报未知顶层键），并在 `rddf planner feedback --recompute` 的 help 里注明。若要求「未知键也报」，需把顶层改 `false` 并接受每次新增键都要改 schema。
- **已知未覆盖（明确不做）**：① 手工复制条目造成的 **`feedback_id` 重复** —— 能构造 `FeedbackEntry`，S1 抓不到；`acknowledge` 只改第一条（`:190-194` 的 `break`），其余留 open。本提案**不查**（重复 id 不是结构错，是语义错，需要「id 唯一性」这一独立判据）⇒ 另案（backlog：planner-feedback-id-uniqueness）。② 双根仓（`STATE_ROOT != PROJECT_ROOT`）—— 见 lifecycle 提案边界的 same backlog。
- **CI 影响：零**，且是**有意**的。`_GATES` 显式列举（`skills/rdd-doctor/scripts/doctor_main.py:72-102`），新 category 不在 structured / advisory 任一 gate 里 ⇒ `./test.sh --gates` 与 `.github/workflows/test.yml` 都不会跑到它（AC-11 把它变成机判）。**不要**把它加进 `structural` gate —— 一旦 `wire-builder-acfail-routing-*` 开始路由条目，S1 会随条目形态变化而红。
- **顺序**：本提案是批次里的**第一件**（观察面 + 数据保全先于被观察对象）。原 `wire-builder-acfail-routing-*` 的 D2 已并入本提案（W#6），所以那份只剩 D1 一处阻塞。
- **边界**：不修 `route_feedback` 的写入形态（接线提案的 scope）；不合并进 `state` category（R3 已登记 backlog）；不改 `acknowledge/resolve/dismiss/prune` 的迁移语义。
