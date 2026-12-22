# Debt record — wire-review-debt-gate-phase25

> 本文件是 ADR-0014 要求的遗留登记。P2.5 债务门在本 change 的 diff 上报 38 个标记，
> 逐条分类如下：**全部是词表定义与测试夹具，没有一条是待办遗留**。
> 采集时间 2026-12-20，来源 `check_review_debt_recorded(..., diff_base="HEAD")`。

| 文件 | 命中数 | 性质 | 判定 |
|---|---|---|---|
| `tests/unit/test_review_debt_checker.py` | 19 | 检测器的测试夹具（`# TODO: nested marker` 等）——fixture 必须含裸标记，否则断言无法证明检测有效 | 有意为之，不修 |
| `skills/rdd-doctor/scripts/checks/review_debt_check.py` | 9 | 词表本身（该文件在 doctor 侧已列入 `_VOCABULARY_FILES` 豁免） | 有意为之，不修 |
| `_lib/review_debt_checker.py` | 8 | `_TODO_PATTERN` / `_TICKETED_PATTERN` 的正则字面量与 docstring 举例 | 有意为之，不修 |
| `skills/rdd-builder/scripts/phase2_5_review.sh` | 2 | 阻断文案里的「未登记的 TODO」字样 | 有意为之，不修 |

## 本 change 新引入的真实待办

无。本 change 没有引入任何需要后续实现的 `TODO/FIXME/HACK/WORKAROUND`。

## 顺带暴露的设计缺口（另案（已登记：debt-record-path-corpus-collision / share-review-debt-exemption-policy），不在本 change 修）

债务门与 doctor 的 `review-debt` 类别面对同一类噪声，但只有 doctor 有豁免策略
（`tests/**`、`_VOCABULARY_FILES`、`<TODO>` 占位符——见该文件 docstring 的自述：
「A diagnostic that is 100% noise gets ignored」）。门若缺同一策略，**任何触碰检测器自身或其测试的
change 都会被自己的词表卡住**，即本 change 实测的情形。

修法需要共享豁免策略到 `_lib`（与本次 `_TICKETED_PATTERN` 上提同理），属判据变更 ⇒
已作为 noted feedback 登记，等 planner/architect 决定是否立项，不在本 change 顺手做。
