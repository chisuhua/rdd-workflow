#!/usr/bin/env bash
# Phase 0: 5-option approval gate (auto-pick by default per 用户 UX 需求)
# - 1 approve: continue to Phase 1 plan gen (writes proposal.md + spec-delta per ADR-0025)
# - 2 reject / 3 defer / 4 revise: route via rddf feedback add (single-writer, per ADR-0037)
# - 5 dispatch-quick: NEW per ADR-0048; reads .planner-handoff.json::recommended_route;
#   creates .rddf/state/rdd-quick-context.json and delegates to skill_use("rdd-quick").
#
# 默认 auto-pick (per 用户 UX 需求 2026-09-10): AI 代理基于
# planner advisory + AC count 自动选择 1 或 5, 不需要用户输入.
# 仅在 RDDF_REQUIRE_USER_CONFIRM=yes 或低置信度场景下问用户.
set -euo pipefail

CHANGE_NAME="${1:-}"
# --- 上游阶段守卫（fix-worktree-state-write-target）-------------------------
# cwd 在 linked worktree 且未显式设置 PROJECT_ROOT 时，state 会写进 worktree 的
# gitignored 副本（主仓永远读不到）⇒ rc=3 拒绝，并给出 main 根路径。
# helper 不可得 ⇒ 放行（诊断型守卫 fail-open，不改既有行为）。
_rddf_pkg="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")")/../../.." 2>/dev/null && pwd -P || true)"
if [ -n "$_rddf_pkg" ] && [ -f "$_rddf_pkg/_lib/worktree.sh" ]; then
    # shellcheck source=/dev/null
    . "$_rddf_pkg/_lib/worktree.sh"
    guard_stage_script_cwd || exit $?
else
    printf '⚠️  RDD_PKG_ROOT_UNRESOLVED: 无法解析包根（self=%s）\n' "${BASH_SOURCE[0]:-$0}" >&2
fi
unset _rddf_pkg
PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd -P)"

AUTO_APPROVE=0
DISPATCH_QUICK=0
REQUIRE_CONFIRM="${RDDF_REQUIRE_USER_CONFIRM:-no}"
for arg in "$@"; do
    case "$arg" in
        --auto-approve) AUTO_APPROVE=1 ;;
        --dispatch-quick) DISPATCH_QUICK=1 ;;
        --require-confirm) REQUIRE_CONFIRM="yes" ;;
    esac
done
# ADR-0065 Decision 2: 显式 improvement 来源（一个 improvement 派生多个 change 时使用）。
# 用前置扫描而非改写主参数循环：值型参数在 for-in-$@ 里取不到后继，且现有循环只认开关。
FROM_IMPROVEMENT=""
_prev_arg=""
for _arg in "$@"; do
    case "$_arg" in
        --from-improvement=*) FROM_IMPROVEMENT="${_arg#--from-improvement=}" ;;
    esac
    case "$_prev_arg" in
        --from-improvement) FROM_IMPROVEMENT="$_arg" ;;
    esac
    _prev_arg="$_arg"
done

export AUTO_APPROVE DISPATCH_QUICK REQUIRE_CONFIRM REPO_ROOT FROM_IMPROVEMENT

if [ -z "$CHANGE_NAME" ]; then
    echo "phase0_approval.sh requires <change-name>" >&2
    exit 2
fi

echo "=== Phase 0: Approval Gate for $CHANGE_NAME (auto-pick mode) ==="

# Read planner advisory (per ADR-0048 §Decision 3)
PLANNER_ROUTE="unknown"
if [ -f "$PROJECT_ROOT/.rddf/state/.planner-handoff.json" ]; then
    PLANNER_ROUTE=$(python3 -c "
import json
from pathlib import Path
p = Path('$PROJECT_ROOT/.rddf/state/.planner-handoff.json')
try:
    d = json.loads(p.read_text())
    print(d.get('recommended_route', 'unknown'))
except Exception:
    print('unknown')
" 2>/dev/null || echo "unknown")
fi
echo "Planner advisory: recommended_route = $PLANNER_ROUTE"

# ── ADR-0065 Decision 1/2/3/4 ────────────────────────────────────────────────
# 数据源按用途分治：生成真源 = improvement（proposal 不能是自己的源）；
# AC 计数源 = proposal.md 优先（预置/手工编辑的 proposal 代表用户最后编辑）。
PROPOSAL_FILE="$PROJECT_ROOT/openspec/changes/$CHANGE_NAME/proposal.md"
BUILDER_HANDOFF_FILE="$PROJECT_ROOT/.rddf/state/builder/$CHANGE_NAME.json"
LLM_DECISION="${RDDF_LLM_DECISION:-auto}"

# improvement 名必须是文件名主干：拒绝分隔符、穿越与 shell 特殊字符
# （形状同 _lib/planner_attach.py 的 resolve+parent 判定）
_validate_improvement_name() {
    local n="$1"
    [ -n "$n" ] || return 1
    case "$n" in
        */*|*..*|*' '*|*'$'*|*'`'*|*'"'*|*"'"*|*';'*|*'|'*) return 1 ;;
    esac
    [[ "$n" =~ ^[A-Za-z0-9._-]+$ ]] || return 1
    return 0
}

HANDOFF_IMPROVEMENT=""
if [ -f "$BUILDER_HANDOFF_FILE" ]; then
    HANDOFF_IMPROVEMENT=$(BH="$BUILDER_HANDOFF_FILE" python3 -c '
import json, os
try:
    with open(os.environ["BH"], encoding="utf-8") as f:
        print((json.load(f) or {}).get("improvement_name") or "")
except Exception:
    print("")
' 2>/dev/null || echo "")
fi

if [ -n "$FROM_IMPROVEMENT" ] && [ -n "$HANDOFF_IMPROVEMENT" ] \
   && [ "$FROM_IMPROVEMENT" != "$HANDOFF_IMPROVEMENT" ]; then
    echo "ERROR: improvement 来源冲突 —— --from-improvement=$FROM_IMPROVEMENT 与 builder-handoff improvement_name=$HANDOFF_IMPROVEMENT 不一致" >&2
    echo "HINT: 二者择一（改 CLI 参数，或清掉 handoff 里的 improvement_name）。本脚本不静默择一 (ADR-0065 Decision 2)" >&2
    exit 2
fi

RESOLVED_IMPROVEMENT=""
RESOLUTION_SOURCE="none"
if [ -n "$FROM_IMPROVEMENT" ]; then
    # 显式来源：非法名或缺文件一律 fail-loud（不回落 basename，静默回落等于没指定）
    if ! _validate_improvement_name "$FROM_IMPROVEMENT"; then
        echo "ERROR: --from-improvement 名称非法（不得含路径分隔符 / 空格 / shell 特殊字符）: '$FROM_IMPROVEMENT'" >&2
        exit 2
    fi
    if [ ! -f "$PROJECT_ROOT/.rddf/improvements/$FROM_IMPROVEMENT.md" ]; then
        echo "ERROR: --from-improvement 指向的 improvement 不存在: $PROJECT_ROOT/.rddf/improvements/$FROM_IMPROVEMENT.md" >&2
        exit 2
    fi
    RESOLVED_IMPROVEMENT="$FROM_IMPROVEMENT"
    RESOLUTION_SOURCE="cli"
elif [ -n "$HANDOFF_IMPROVEMENT" ] && _validate_improvement_name "$HANDOFF_IMPROVEMENT" \
     && [ -f "$PROJECT_ROOT/.rddf/improvements/$HANDOFF_IMPROVEMENT.md" ]; then
    RESOLVED_IMPROVEMENT="$HANDOFF_IMPROVEMENT"
    RESOLUTION_SOURCE="handoff"
elif [ -f "$PROJECT_ROOT/.rddf/improvements/$CHANGE_NAME.md" ]; then
    RESOLVED_IMPROVEMENT="$CHANGE_NAME"
    RESOLUTION_SOURCE="basename"
fi
IMPROVEMENT_FILE="$PROJECT_ROOT/.rddf/improvements/${RESOLVED_IMPROVEMENT:-$CHANGE_NAME}.md"
HAS_PROPOSAL="no"; [ -f "$PROPOSAL_FILE" ] && HAS_PROPOSAL="yes"
HAS_IMPROVEMENT="no"; [ -n "$RESOLVED_IMPROVEMENT" ] && HAS_IMPROVEMENT="yes"

AC_COUNT=0
_count_ac() {
    local f="$1" n
    n=$(grep -cE '^- \[[ x]\]' "$f" 2>/dev/null || true)
    [[ "$n" =~ ^[0-9]+$ ]] || n=0
    echo "${n:-0}"
}

if [ "$HAS_PROPOSAL" = "yes" ]; then
    AC_COUNT=$(_count_ac "$PROPOSAL_FILE")
    echo "AC count: $AC_COUNT (from proposal.md ## 验收标准)"
    # ADR-0065 Decision 1 的边界：proposal 只是**骨架**（0 条 AC）而 improvement 有 AC 时，
    # 计数必须落到生成真源上 —— 否则会把「case 1 正要靠 improvement 填 proposal」这一
    # 正常流程误判成空验收（骨架 proposal 是被修复的对象，不是拒绝的理由）。
    if [ "$AC_COUNT" -eq 0 ] && [ "$HAS_IMPROVEMENT" = "yes" ]; then
        AC_COUNT=$(_count_ac "$IMPROVEMENT_FILE")
        [ "$AC_COUNT" -eq 0 ] || echo "AC count: $AC_COUNT (proposal.md 为骨架 ⇒ 回落生成真源 .rddf/improvements/$RESOLVED_IMPROVEMENT.md)"
    fi
elif [ "$HAS_IMPROVEMENT" = "yes" ]; then
    AC_COUNT=$(_count_ac "$IMPROVEMENT_FILE")
    echo "AC count: $AC_COUNT (from .rddf/improvements/$RESOLVED_IMPROVEMENT.md ## Acceptance, 生成真源)"
fi
echo "Improvement source: $RESOLUTION_SOURCE${RESOLVED_IMPROVEMENT:+ ($RESOLVED_IMPROVEMENT)}"
# Decision 4: grep -c 无命中时打印 0 且 exit 1，旧的 "|| echo 0" 会让 AC_COUNT 变成 "0\n0"
# 从而使下面的数值比较静默报错 —— 归一为单个整数。
[[ "$AC_COUNT" =~ ^[0-9]+$ ]] || AC_COUNT=0

# Decision 3 E1: 执行路由必须有可用源 —— 判定放在 auto-pick 之前，
# 否则「两个源都缺」会因 AC_COUNT=0 被 auto-pick 静默送进 case 5。
_source_gate() {
    if [ "$HAS_PROPOSAL" = "no" ] && [ "$HAS_IMPROVEMENT" = "no" ]; then
        echo "ERROR: P0 无可用的 change 输入源 (ADR-0065 Decision 3 E1)" >&2
        echo "  缺失: $PROPOSAL_FILE" >&2
        echo "  缺失: $PROJECT_ROOT/.rddf/improvements/$CHANGE_NAME.md" >&2
        echo "  出口: ① --from-improvement <improvement-name>（一 improvement 派生多 change）" >&2
        echo "        ② 先创建上述 improvement（add-improve / rdd-planner）" >&2
        return 1
    fi
    if [ "$AC_COUNT" -eq 0 ]; then
        echo "ERROR: 源存在但可计数的 AC 为 0 ⇒ 拒绝进入执行路由 (ADR-0065 Decision 3/4)" >&2
        echo "  HINT: verifier 对「0 条 AC」是 pass-through，静默放行即假绿" >&2
        return 1
    fi
    return 0
}

GATE_AFTER_READ=0
case "$LLM_DECISION:$REQUIRE_CONFIRM" in
    reject:*|defer:*|revise:*)
        : ;;                                  # E4: 反馈路由不得被源缺失堵死（拒绝畸形 change 是合法逃生口）
    ask-user:*|*:yes)
        GATE_AFTER_READ=1 ;;                  # 交互路径：读到 choice 之后再判
    *)
        _source_gate || exit 2 ;;
esac

# Show 5-option context (always, for human review)
echo ""
echo "1) approve       2) reject       3) defer       4) revise       5) dispatch-quick"
if [ "$PLANNER_ROUTE" = "simple" ] && [ "$AC_COUNT" -le 2 ]; then
    echo "💡 Planner advisory=simple + AC ≤ 2 → option 5 (dispatch-quick) recommended"
fi
echo ""

# Decision logic (per 用户 UX 需求 + ADR-0049 + ADR-0050):
# - --auto-approve CLI flag → case 1 (existing)
# - --dispatch-quick CLI flag → case 5 (existing, still hard-validates recommended_route=simple)
# - RDDF_LLM_DECISION env var (NEW per ADR-0050 GAP-1 fix): AI 代理 LLM 推理结果
#     approve / dispatch-quick / reject / defer / revise → 强制 case X
#     ask-user → 强制 ASK USER (per SKILL.md 阶段 0.0.5 用户介入门控 5 条件)
#     auto → 用 bash 默认 auto-pick 逻辑
# - RDDF_REQUIRE_USER_CONFIRM=yes → ask user (per 用户 UX 需求)
# - DEFAULT auto-pick: advisory=simple + AC ≤ 2 → case 5; else → case 1
# LLM_DECISION 已在 ADR-0065 源解析块中定义（同一 env 值，不重复取值）
if [ "${AUTO_APPROVE:-0}" = "1" ]; then
    choice="1"
    echo "🤖 Auto-pick (--auto-approve CLI): option 1 (approve)"
elif [ "${DISPATCH_QUICK:-0}" = "1" ]; then
    if [ "$PLANNER_ROUTE" != "simple" ]; then
        echo "ERROR: --dispatch-quick requires recommended_route=simple, got $PLANNER_ROUTE" >&2
        exit 2
    fi
    choice="5"
    echo "🤖 Auto-pick (--dispatch-quick CLI): option 5 (dispatch-quick)"
elif [ "$LLM_DECISION" = "ask-user" ]; then
    # LLM signals low confidence (4 conditions per SKILL.md 阶段 0.0.5):
    # - planner advisory=unknown
    # - LLM assessment=unknown
    # - LLM 与 planner advisory 冲突
    # - LLM 检测到 complex + 与 advisory 不一致
    echo "🤔 LLM signals low confidence (RDDF_LLM_DECISION=ask-user) — asking user"
    echo "   Planner advisory: $PLANNER_ROUTE"
    read -r -p "Choose [1-5]: " choice
elif [ "$LLM_DECISION" = "approve" ]; then
    choice="1"
    echo "🤖 Auto-pick (LLM=approve): option 1 (approve)"
elif [ "$LLM_DECISION" = "dispatch-quick" ]; then
    if [ "$PLANNER_ROUTE" != "simple" ]; then
        echo "ERROR: LLM=dispatch-quick requires recommended_route=simple, got $PLANNER_ROUTE" >&2
        exit 2
    fi
    choice="5"
    echo "🤖 Auto-pick (LLM=dispatch-quick): option 5 (dispatch-quick)"
elif [ "$LLM_DECISION" = "reject" ]; then
    choice="2"
    echo "🤖 Auto-pick (LLM=reject): option 2 (reject)"
elif [ "$LLM_DECISION" = "defer" ]; then
    choice="3"
    echo "🤖 Auto-pick (LLM=defer): option 3 (defer)"
elif [ "$LLM_DECISION" = "revise" ]; then
    choice="4"
    echo "🤖 Auto-pick (LLM=revise): option 4 (revise)"
elif [ "$LLM_DECISION" != "auto" ]; then
    echo "ERROR: RDDF_LLM_DECISION must be approve|dispatch-quick|reject|defer|revise|ask-user|auto, got '$LLM_DECISION'" >&2
    exit 2
elif [ "$REQUIRE_CONFIRM" = "yes" ]; then
    # User explicitly requires confirmation
    echo "🤔 RDDF_REQUIRE_USER_CONFIRM=yes — asking user"
    read -r -p "Choose [1-5]: " choice
else
    # DEFAULT: auto-pick based on planner advisory + AC count (per 用户 UX 需求)
    if [ "$PLANNER_ROUTE" = "simple" ] && [ "$AC_COUNT" -le 2 ]; then
        choice="5"
        echo "🤖 Auto-pick (default): option 5 (dispatch-quick)"
        echo "   理由: advisory=simple + AC ≤ 2 → 走 rdd-quick 路径"
    else
        choice="1"
        echo "🤖 Auto-pick (default): option 1 (approve)"
        echo "   理由: advisory=$PLANNER_ROUTE, AC=$AC_COUNT → 走完整 P1-P3 路径"
    fi
    echo "   (如需用户介入, 设 RDDF_REQUIRE_USER_CONFIRM=yes)"
fi

# ADR-0065 Decision 3: 交互路径在读到 choice 之后补源判定（E1 仍覆盖执行路由）
if [ "$GATE_AFTER_READ" = "1" ]; then
    case "$choice" in
        1|5) _source_gate || exit 2 ;;
    esac
fi
# E3: case 5 复用 rdd-quick 的 --from-builder 入口（skills/rdd-quick/SKILL.md:94-96
#     「复用 rdd-builder 已生成的 proposal.md，不重新生成」）⇒ 无 proposal 时派发
#     只会留下悬空的 proposal_path，必须拒绝并指示先走 case 1。
if [ "$choice" = "5" ] && [ "$HAS_PROPOSAL" = "no" ]; then
    echo "ERROR: dispatch-quick 需要已存在的 proposal.md（rdd-quick --from-builder 复用它），当前缺失 (ADR-0065 Decision 3 E3)" >&2
    echo "  出口: 先走 case 1 由 improvement 生成 proposal.md，再 dispatch-quick" >&2
    exit 2
fi

case "$choice" in
    1)
        echo "approved"
        # IMPROVEMENT_FILE 由上方 ADR-0065 来源解析块给出（可能是派生自兄弟 change 的 improvement）
        CHANGE_DIR="$PROJECT_ROOT/openspec/changes/$CHANGE_NAME"

        REGISTER_CHANGE=0
        if [ -f "$IMPROVEMENT_FILE" ]; then
            # Only a change that actually got created may be registered — an
            # orphan iteration entry for a non-existent change dir is exactly
            # the phantom that store.set_deps_info warns about.
            REGISTER_CHANGE=1
            # AC-11：生成失败不得留下空 openspec/changes/<name>/ 目录
            # ⇒ 目录延后到真正落盘时才 mkdir（先记录它原本是否存在，供失败回滚判断）。
            CHANGE_DIR_EXISTED_BEFORE=0
            if [ -d "$CHANGE_DIR" ]; then
                CHANGE_DIR_EXISTED_BEFORE=1
            fi

            # ⚠ **delta 先于 proposal 生成**（2026-11-27）：delta 的形态守卫会在**退化形态**时
            # 拒绝生成 ⇒ 若先写 proposal 再写 delta，守卫拒绝时会留下「有 proposal、无 delta」
            # 的半成品态（AC14）。先跑 delta ⇒ 拒绝时两个产物都不落盘。
            #
            # ⚠ **临时文件 + 成功后 mv**（AC14）：`> "$FILE"` 的**重定向先于 python 执行**
            # ⇒ 生成失败时留下**零长度文件** ⇒ 幂等检查 `[ ! -f "$FILE" ]` 为假
            # ⇒ 后续重试**永久静默跳过**该产物的生成。
            #
            # D3 spec-delta 的落点目录：声明了 `**delta**: modified <capability>` ⇒
            # `specs/<capability>/`（design D-3；openspec 的 delta 以 capability 为单位）；
            # 未声明 ⇒ 保持历史形态 `specs/<change-name>/`（**新旧并存**，既有 change 不迁）。
            TARGET_CAP=""
            if [ -f "$IMPROVEMENT_FILE" ]; then
                TARGET_CAP=$(OUTPUT_MODE=target-capability CHANGE_NAME="$CHANGE_NAME" \
                    IMPROVEMENTS_PATH="$IMPROVEMENT_FILE" \
                    python3 "$SCRIPT_DIR/generate_full_proposal.py" 2>/dev/null || true)
            fi
            DELTA_DIR="$CHANGE_DIR/specs/${TARGET_CAP:-$CHANGE_NAME}"
            DELTA_FILE="$DELTA_DIR/spec.md"
            DELTA_WRITTEN=0
            if [ ! -f "$DELTA_FILE" ] && [ -f "$IMPROVEMENT_FILE" ]; then
                DELTA_TMP="$(mktemp)"
                DELTA_ERR="$(mktemp)"
                DELTA_RC=0
                OUTPUT_MODE=spec-delta CHANGE_NAME="$CHANGE_NAME" \
                    IMPROVEMENTS_PATH="$IMPROVEMENT_FILE" PROJECT_ROOT="$PROJECT_ROOT" \
                    python3 "$SCRIPT_DIR/generate_full_proposal.py" > "$DELTA_TMP" 2>"$DELTA_ERR" || DELTA_RC=$?
                if [ "$DELTA_RC" -eq 3 ]; then
                    # **未声明 delta**（opt-in）⇒ 跳过，不算失败：没有 delta 就没有退化 delta。
                    rm -f "$DELTA_TMP" "$DELTA_ERR"
                    echo "ℹ️  未声明 **delta** ⇒ 不生成 spec delta（如需 delta 请提供 **delta** + **语义要求**）"
                elif [ "$DELTA_RC" -ne 0 ]; then
                    cat "$DELTA_ERR" >&2
                    rm -f "$DELTA_TMP" "$DELTA_ERR"
                    echo "❌ delta 生成失败 ⇒ 已清理临时文件（不留空文件、不留半成品、可重试）" >&2
                    exit 1
                else
                    rm -f "$DELTA_ERR"
                    mkdir -p "$DELTA_DIR"
                    mv "$DELTA_TMP" "$DELTA_FILE"
                    DELTA_WRITTEN=1
                    echo "✅ D3 spec-delta written: $DELTA_FILE"
                fi
            fi

            # ADR-0065 Decision 5: 兄弟 change = 同一 improvement 派生出的其它 change。
            # 已归档的带上归档日与 commit，未归档的只给名字（verifier 据此区分归属）。
            SIBLING_CHANGES=$(SI="$RESOLVED_IMPROVEMENT" CUR="$CHANGE_NAME" ROOT="$PROJECT_ROOT" python3 -c '
import glob, json, os
si, cur, root = os.environ["SI"], os.environ["CUR"], os.environ["ROOT"]
names = []
for f in sorted(glob.glob(os.path.join(root, ".rddf", "state", "builder", "*.json"))):
    try:
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception:
        continue
    name = d.get("change_name") or os.path.basename(f)[:-5]
    if not name or name == cur:
        continue
    # 归属两种形态：① handoff 显式记了 improvement_name（派生 change）；
    # ② change 名 == improvement 名（1:1 主 change）—— 后者是**旧 change 的常态**
    # （handoff 早于本特性时没有 improvement_name 字段）⇒ 不认它，派生 change 的
    # siblings 会是空列表，AC 共享的归属信息就丢了（verifier 无法区分谁交付了哪条 AC）。
    if (d.get("improvement_name") or "") != si and name != si:
        continue
    names.append(name)
try:
    with open(os.path.join(root, ".rddf", "state", "iteration.json"), encoding="utf-8") as fh:
        it = json.load(fh)
except Exception:
    it = {}
idx = {c.get("name"): c for c in (it.get("changes") or []) if isinstance(c, dict)}
out = []
for n in sorted(names):
    c = idx.get(n) or {}
    if c.get("status") in ("archived", "archived_partial"):
        # commit = 该 change 的**实现提交**（ADR-0064：openspec 分支 tip）——
        # 不是 archive_commit_sha（那个字段在 tracked=false 下恒为空、在 tracked=true
        # 下指归档提交 ⇒ 两种仓配置含义不同 ⇒ 归属字段用统一语义）。
        out.append(n + ":" + (c.get("archived_at") or "")[:10] + ":" + (c.get("implementation_commit_sha") or ""))
    else:
        out.append(n)
print(",".join(out))
' 2>/dev/null || echo "")

            PROPOSAL_TMP="$(mktemp)"
            PROPOSAL_RC=0
            CHANGE_NAME="$CHANGE_NAME" IMPROVEMENTS_PATH="$IMPROVEMENT_FILE" \
                PROJECT_ROOT="$PROJECT_ROOT" \
                SOURCE_IMPROVEMENT="$RESOLVED_IMPROVEMENT" SIBLING_CHANGES="$SIBLING_CHANGES" \
                python3 "$SCRIPT_DIR/generate_full_proposal.py" > "$PROPOSAL_TMP" || PROPOSAL_RC=$?
            if [ "$PROPOSAL_RC" -ne 0 ]; then
                rm -f "$PROPOSAL_TMP"
                # AC-11 / AC14：生成失败不留半成品 —— 回滚本次已写的 delta，
                # 且若 change 目录原本不存在，整目录删除（不留空目录）。
                if [ "$DELTA_WRITTEN" -eq 1 ]; then
                    rm -f "$DELTA_FILE"
                    rmdir "$DELTA_DIR" 2>/dev/null || true
                    rmdir "$CHANGE_DIR/specs" 2>/dev/null || true
                fi
                if [ "$CHANGE_DIR_EXISTED_BEFORE" -eq 0 ]; then
                    rm -rf "$CHANGE_DIR"
                fi
                echo "❌ proposal 生成失败 ⇒ 已清理临时文件（不留半成品、可重试）" >&2
                exit 1
            fi
            mkdir -p "$CHANGE_DIR"
            mv "$PROPOSAL_TMP" "$PROPOSAL_FILE"
            echo "✅ proposal.md populated from improvement 5-段 content"

            # canonical P0 路径也产出 roadmap-meta.yaml（ADR-0027 §6.3 的写侧 —— design D-D）
            # ⚠ 只在存在**有效** issue 关联时落盘；无关联 ⇒ 不写该文件（与改动前一致 ⇒ 零影响，AC-3）
            META_FRAG="$(OUTPUT_MODE=roadmap-meta IMPROVEMENTS_PATH="$IMPROVEMENT_FILE" \
                        python3 "$SCRIPT_DIR/generate_full_proposal.py" 2>/dev/null || true)"
            if [ -n "$META_FRAG" ]; then
                printf '%s' "$META_FRAG" > "$CHANGE_DIR/roadmap-meta.yaml"
                echo "✅ roadmap-meta.yaml populated (top-level issue_refs / gh_repo)"
            fi

            # .openspec.yaml：canonical P0 路径此前不写它 ⇒ 无 delta 的 change 被 openspec validate
            # 判 "No deltas found"（本仓既存缺陷）。这里按 CLI 契约写最小 metadata：
            #   schema 取 openspec/config.yaml 的 defaultSchema（缺省 spec-driven）
            #   skip_specs: true 仅当该 change **没有任何 spec delta 文件**（有 delta ⇒ 不跳过）
            # 已存在则不覆盖（幂等/重跑）。
            if [ ! -f "$CHANGE_DIR/.openspec.yaml" ]; then
                HAS_DELTA=0
                if [ -d "$CHANGE_DIR/specs" ] && find "$CHANGE_DIR/specs" -name '*.md' -print -quit | grep -q .; then
                    HAS_DELTA=1
                fi
                DEFAULT_SCHEMA="spec-driven"
                if [ -f "$PROJECT_ROOT/openspec/config.yaml" ]; then
                    _s=$(grep -E '^[[:space:]]*defaultSchema:' "$PROJECT_ROOT/openspec/config.yaml" | head -1 | awk '{print $2}' | tr -d "\"'" || true)
                    [ -n "${_s:-}" ] && DEFAULT_SCHEMA="$_s"
                fi
                {
                    printf 'schema: %s\n' "$DEFAULT_SCHEMA"
                    printf 'created: %s\n' "$(date +%Y-%m-%d)"
                    if [ "$HAS_DELTA" -eq 0 ]; then
                        printf 'skip_specs: true\n'
                    fi
                } > "$CHANGE_DIR/.openspec.yaml"
                echo "✅ .openspec.yaml written (schema=$DEFAULT_SCHEMA skip_specs=$((1-HAS_DELTA)))"
            fi
        else
            echo "⚠️  improvement 源缺失（解析结果: $RESOLUTION_SOURCE），保留既有 proposal.md 内容；这不是骨架重建"
        fi
        # Write builder handoff approval_status=approved
        RESOLVED_IMPROVEMENT="$RESOLVED_IMPROVEMENT" python3 -c "
import os
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.builder_handoff import write_builder_handoff
from datetime import datetime, timezone
write_builder_handoff(
    project_root='$PROJECT_ROOT',
    change_name='$CHANGE_NAME',
    current_phase='phase-1',
    approval_status='approved',
    improvement_name=os.environ.get('RESOLVED_IMPROVEMENT') or None,
)
print('builder-handoff v1.1: approval_status=approved written')
" || echo "(builder-handoff write deferred; non-blocking)"

        # Register the change in iteration.json.
        #
        # The archive-side sync (sync_iteration_after_archive /
        # force_mark_archived) only UPDATES existing entries — nothing ever
        # CREATED them, so a change was invisible to `rddf status` /
        # `rddf feature` / deps until someone hand-edited the JSON.
        # store.set_status creates the entry when it is missing and keeps the
        # other fields of an existing one (idempotent).
        #
        # Non-blocking by design: a missing / unreadable / locked
        # iteration.json must not fail the approval, and a MISSING file must
        # not be created half-baked (the archive-side sync will pick the
        # change up if it ever appears).
        PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" \
        REGISTER_CHANGE="$REGISTER_CHANGE" python3 - <<'PYEOF'
import os, sys
root = os.environ["PROJECT_ROOT"]
name = os.environ["CHANGE_NAME"]
sys.path.insert(0, os.environ["REPO_ROOT"])
if os.environ.get("REGISTER_CHANGE", "0") != "1":
    sys.exit(0)
try:
    from skills._lib.iteration import store
except Exception as exc:
    print(f"⚠️  phase0: iteration store unavailable ({exc}) — change not registered", file=sys.stderr)
    sys.exit(0)

iter_path = os.path.join(root, ".rddf", "state", "iteration.json")
if not os.path.isfile(iter_path):
    print("⚠️  phase0: iteration.json not found — change not registered", file=sys.stderr)
    sys.exit(0)

# Detect corruption BEFORE writing. store.load() does NOT raise on a corrupt
# file: it backs it up and returns an empty document — writing into that would
# overwrite the corrupt file with a single-entry document and silently drop
# every other change from the status views. The read-only verbose reader
# distinguishes missing / invalid JSON / schema-invalid without side effects.
data, err = store._read_unlocked_verbose(iter_path)
if err:
    print(f"⚠️  phase0: iteration.json is invalid ({err}) — change not registered",
          file=sys.stderr)
    sys.exit(0)

existing = next((c for c in data.get("changes", []) if c.get("name") == name), None)
if existing is not None and existing.get("status") not in (None, "", "planned"):
    # Never downgrade an entry that is already under way (in_worktree /
    # review / completed / archived) — a re-approve must not resurrect it.
    print(f"✅ already registered in iteration.json: {name} "
          f"(status={existing.get('status')}) — left untouched")
    sys.exit(0)

try:
    data = store.set_status(data, name, "proposed")
    store.save(root, data)
except Exception as exc:
    print(f"⚠️  phase0: registering the change in iteration.json failed ({exc})", file=sys.stderr)
    sys.exit(0)
print(f"✅ registered in iteration.json: {name}")
PYEOF
        exit 0
        ;;
    2)
        echo "rejected"
        rddf feedback add "$CHANGE_NAME" --from rdd-builder --kind rejected --body "Rejected in Phase 0" || echo "(feedback add deferred)"
        exit 0
        ;;
    3)
        echo "deferred"
        rddf feedback add "$CHANGE_NAME" --from rdd-builder --kind blocked --body "Deferred in Phase 0" || echo "(feedback add deferred)"
        exit 0
        ;;
    4)
        echo "revising"
        rddf feedback add "$CHANGE_NAME" --from rdd-builder --kind needs-revision --body "Revision requested in Phase 0" || echo "(feedback add deferred)"
        exit 1
        ;;
    5)
        echo "dispatch-quick (per ADR-0048 §Decision 3)"
        if [ "$PLANNER_ROUTE" != "simple" ]; then
            echo "ERROR: dispatch-quick requires recommended_route=simple, got $PLANNER_ROUTE" >&2
            echo "HINT: User explicitly bypassed recommendation; continuing anyway" >&2
        fi

        NOW=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

        # Read LLM dispatch_quick_review if present (per ADR-0049)
        # Warning-only; does NOT block dispatch (HARD pause = user is final decision)
        LLM_COMPLEXITY="unset"
        LLM_CONCERNS=""
        BUILDER_HANDOFF="$PROJECT_ROOT/.rddf/state/builder/$CHANGE_NAME.json"
        if [ -f "$BUILDER_HANDOFF" ]; then
            LLM_COMPLEXITY=$(python3 -c "
import json
try:
    with open('$BUILDER_HANDOFF') as f:
        d = json.load(f)
    review = d.get('dispatch_quick_review') or {}
    print(review.get('complexity_confirmed', 'unset'))
except Exception:
    print('unset')
" 2>/dev/null || echo "unset")
            if [ "$LLM_COMPLEXITY" = "complex" ]; then
                LLM_CONCERNS=$(python3 -c "
import json
try:
    with open('$BUILDER_HANDOFF') as f:
        d = json.load(f)
    review = d.get('dispatch_quick_review') or {}
    concerns = review.get('concerns', [])
    print('; '.join(concerns) if concerns else '(no concerns listed)')
except Exception:
    print('')
" 2>/dev/null || echo "")
                echo ""
                echo "⚠️  LLM hidden complexity check detected 'complex' (per ADR-0049)"
                echo "    Concerns: $LLM_CONCERNS"
                echo "    User already chose option 5; continuing per HARD pause contract"
                echo ""
            fi
        fi

        # Write rdd-quick-context.json (per ADR-0048 §Decision 3 + ADR-0049 LLM signal)
        python3 -c "
import json
from pathlib import Path
ctx = {
    'change_name': '$CHANGE_NAME',
    'proposal_path': 'openspec/changes/$CHANGE_NAME/proposal.md',  # isolation-ok: 记录的是相对路径描述字段，本脚本不据此做 IO
    'from_builder': True,
    'dispatched_at': '$NOW',
    'expected_outcome': 'completed',
    'planner_advisory': {
        'recommended_route': '$PLANNER_ROUTE',
        'rationale': 'planner-handoff.json::recommended_route at dispatch time',
    },
    'llm_advisory': {
        'complexity_confirmed': '$LLM_COMPLEXITY',
        'concerns': '$LLM_CONCERNS',
        'rationale': 'builder-handoff::dispatch_quick_review at dispatch time (per ADR-0049)',
    },
    'ac_count': $AC_COUNT,
}
out_path = Path('$PROJECT_ROOT') / '.rddf' / 'state' / 'rdd-quick-context.json'
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(json.dumps(ctx, indent=2))
print(f'rdd-quick-context.json written: {out_path}')
"

        # Write builder-handoff approval_status=dispatched_to_quick (per ADR-0048)
        python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.builder_handoff import update_builder_handoff
# Merge, not overwrite: the dispatch_quick_review written just above must
# survive (a full write drops it along with every other phase's fields).
update_builder_handoff(
    '$PROJECT_ROOT',
    '$CHANGE_NAME',
    current_phase='phase-0',
    approval_status='dispatched_to_quick',
    dispatch_quick_at='$NOW',
)
print('builder-handoff v1.1: approval_status=dispatched_to_quick written')
" || echo "(builder-handoff write deferred; non-blocking)"

        # Delegate to rdd-quick with --from-builder flag (per ADR-0048)
        echo ""
        echo "→ 委托 skill_use('rdd-quick') --from-builder"
        echo "  rdd-quick 完成后:"
        echo "    - completed  → 直接 openspec archive <change> --yes (跳过 P1-P3)"
        echo "    - escalated  → 回 P0 重新决策 (用户选 1-4)"
        echo "    - unverified → 回 P0 重新决策 (用户选 1-4)"
        echo ""
        # Emit a marker for the orchestrator to detect; do NOT invoke skill_use directly
        # (must be done by the AI agent in its prose context per skill architecture)
        echo "DISPATCH_TO_QUICK=1 CHANGE_NAME=$CHANGE_NAME"
        exit 0
        ;;
    *)
        echo "invalid choice" >&2
        exit 2
        ;;
esac