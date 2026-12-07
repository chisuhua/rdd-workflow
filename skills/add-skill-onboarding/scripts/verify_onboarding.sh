#!/usr/bin/env bash
# verify_onboarding.sh <skill-name> [--project-root <root>] [--no-tests]
#
# 新增 skill 的 first-use 验证器：
#   1. SKILL.md 存在
#   2. frontmatter 合规（首行 --- / 必填字段 / user-invocable / role 段过 schema）
#   3. 注册完整性（复用 sync_skill_manifest.py --check，单一实现）
#   4. first-use 冒烟（三级 fallback；命中目录必须确有 SKILL.md；仅第 3 级标 WARN）
#   5. 动作清单（USAGE/README/AGENTS/overview/skills-and-handoff 的散文计数 —— 只报告不改）
#   6. 契约测试子集（--no-tests / 在 bats 内运行时跳过）
#
# 退出码：0 = 绿；1 = 红（frontmatter / 注册 / 冒烟 / 契约测试任一失败）；2 = 用法错误。
set -uo pipefail

NAME=""
PROJECT_ROOT=""
WITH_TESTS=1
while [ $# -gt 0 ]; do
    case "$1" in
        --project-root=*) PROJECT_ROOT="${1#--project-root=}" ;;
        --project-root)   PROJECT_ROOT="${2:-}"; shift ;;
        --no-tests)       WITH_TESTS=0 ;;
        -h|--help)
            echo "usage: verify_onboarding.sh <skill-name> [--project-root <root>] [--no-tests]"; exit 0 ;;
        -*) echo "未知参数: $1" >&2; exit 2 ;;
        *)  [ -z "$NAME" ] && NAME="$1" ;;
    esac
    shift
done
if [ -z "$NAME" ]; then
    echo "usage: verify_onboarding.sh <skill-name> [--project-root <root>] [--no-tests]" >&2
    exit 2
fi
[ -z "$PROJECT_ROOT" ] && PROJECT_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
PROJECT_ROOT="$(cd "$PROJECT_ROOT" && pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
SYNC="$SCRIPT_DIR/sync_skill_manifest.py"

FAIL=0
ok()   { echo "  ✅ $*"; }
bad()  { echo "  ❌ $*"; FAIL=1; }

echo "=== verify onboarding: $NAME ==="

# ---- 1. SKILL.md 存在 -------------------------------------------------------
SKILL_MD="$PROJECT_ROOT/skills/$NAME/SKILL.md"
if [ ! -f "$SKILL_MD" ]; then
    bad "SKILL.md 不存在: $SKILL_MD"
    echo "FAIL"
    exit 1
fi
ok "SKILL.md 存在"

# ---- 2. frontmatter 合规 -----------------------------------------------------
# schema 路径由 bash 显式给出（heredoc 里 __file__ 是 '<stdin>'，靠它推路径不可靠）：
# 脚本所在包根 = scripts/../../..；全局安装下 ~/.agents/skills/<name>/scripts → ~/.agents
SKILL_ROLE_SCHEMA="$SCRIPT_DIR/../../../_lib/schemas/skill_role_schema.json"
export SKILL_ROLE_SCHEMA
PROJECT_ROOT="$PROJECT_ROOT" SKILL_MD="$SKILL_MD" python3 - <<'PY' || FAIL=1
import json
import os
import re
import sys
from pathlib import Path

skill_md = Path(os.environ["SKILL_MD"])
schema_path = Path(os.environ["SKILL_ROLE_SCHEMA"]).resolve()

lines = skill_md.read_text(encoding="utf-8").splitlines()
if not lines or lines[0].strip() != "---":
    print("  ❌ frontmatter 缺失（首行必须是 ---）")
    sys.exit(1)
try:
    end = lines.index("---", 1)
except ValueError:
    print("  ❌ frontmatter 未闭合（前 40 行内无第二个 ---）")
    sys.exit(1)

block = "\n".join(lines[1:end])
problems = []


def field(name):
    m = re.search(rf"^{re.escape(name)}\s*:\s*(.+)$", block, re.MULTILINE)
    return m.group(1).strip() if m else None


for required in ("name", "description", "license", "compatibility"):
    if not field(required):
        problems.append(f"缺 frontmatter 字段: {required}")
declared_name = (field("name") or "").strip("\"'")
if declared_name and declared_name != skill_md.parent.name:
    problems.append(f"frontmatter name 与目录名不一致: {declared_name} vs {skill_md.parent.name}")
if not re.search(r"^\s+user-invocable\s*:\s*true\s*$", block, re.MULTILINE):
    problems.append("metadata.user-invocable 必须是 true")
if "role:" not in block:
    problems.append("缺 role: 段（ADR-0028 要求每个 skill 声明 role.boundaries）")
else:
    try:
        import yaml
        from jsonschema import validate

        payload = yaml.safe_load(block)
        validate(instance=payload["role"], schema=json.loads(schema_path.read_text(encoding="utf-8")))
    except Exception as exc:  # noqa: BLE001 — 任何校验异常都算不合规
        problems.append(f"role 段未过 skill_role_schema.json: {exc}")

if problems:
    for problem in problems:
        print(f"  ❌ {problem}")
    sys.exit(1)
print("  ✅ frontmatter 合规（含 role 段 schema 校验）")
PY

# ---- 3. 注册完整性（复用 sync --check） -------------------------------------
SYNC_OUT="$(python3 "$SYNC" --project-root "$PROJECT_ROOT" --check 2>&1)"
SYNC_RC=$?
if [ "$SYNC_RC" -eq 0 ]; then
    ok "注册清单完整（package.json::skills[] + INSTALL.md 表 + 4 处计数）"
else
    if printf '%s' "$SYNC_OUT" | grep -q "package.json::skills\[\] 缺"; then
        bad "package.json::skills[] 缺 $NAME"
    fi
    if printf '%s' "$SYNC_OUT" | grep -q "INSTALL.md 表缺"; then
        bad "skills/INSTALL.md 子技能表缺 $NAME"
    fi
    if printf '%s' "$SYNC_OUT" | grep -q "陈旧项"; then
        bad "package.json::skills[] 存在陈旧项（$(printf '%s' "$SYNC_OUT" | grep '陈旧项' | tr -d '\n')）"
    fi
    if printf '%s' "$SYNC_OUT" | grep -q "计数锚点"; then
        bad "skills/INSTALL.md 计数锚点异常（句式变更？）: $(printf '%s' "$SYNC_OUT" | grep '计数锚点' | tr -d '\n')"
    fi
    if [ "$FAIL" = "0" ]; then
        bad "注册清单校验失败（未归因，原始输出：$SYNC_OUT）"
    fi
fi

# ---- 4. first-use 冒烟 -------------------------------------------------------
RESOLVED=""
LEVEL=""
if [ -d "$PROJECT_ROOT/.opencode/skills/$NAME" ]; then
    RESOLVED="$PROJECT_ROOT/.opencode/skills/$NAME"; LEVEL=1
elif [ -d "${HOME:-/nonexistent}/.agents/skills/$NAME" ]; then
    RESOLVED="${HOME:-}/.agents/skills/$NAME"; LEVEL=2
else
    [ -z "${RDD_WORKFLOW_SRC:-}" ] && export RDD_WORKFLOW_SRC="$PROJECT_ROOT"
    if [ -d "$RDD_WORKFLOW_SRC/skills/$NAME" ]; then
        RESOLVED="$RDD_WORKFLOW_SRC/skills/$NAME"; LEVEL=3
    fi
fi
if [ -z "$RESOLVED" ]; then
    bad "first-use 冒烟：三级 fallback 均未命中 $NAME（本地 / 全局 / 源码）"
elif [ ! -f "$RESOLVED/SKILL.md" ]; then
    bad "first-use 冒烟：命中目录但无 SKILL.md（$RESOLVED）—— 目录存在 ≠ skill 可用"
elif [ "$LEVEL" = "3" ]; then
    echo "  ⚠️  first-use 冒烟：仅命中第 3 级（源码 checkout $RESOLVED）⇒ 尚未重装全局，应跑 bash install.sh --global"
else
    ok "first-use 冒烟：命中第 $LEVEL 级（$RESOLVED）"
fi

# ---- 5. 动作清单（只报告，不改 —— B2 写集边界） ------------------------------
CANON="$(python3 "$SYNC" --project-root "$PROJECT_ROOT" --count)"
echo "  ---- 动作清单（需人工同步；期望值 = canonical $CANON；本脚本只报告不改）----"
check_count() {
    local rel="$1" pattern="$2" label="$3"
    if [ ! -f "$PROJECT_ROOT/$rel" ]; then
        echo "  ·  $rel 不存在 ⇒ 跳过（$label）"
        return 0
    fi
    local hits total bad_line="" line
    hits="$(grep -nE "$pattern" "$PROJECT_ROOT/$rel" || true)"
    if [ -z "$hits" ]; then
        echo "  ⚠️  $rel 未发现锚点（$label）⇒ 若已新增该行请人工确认"
        return 0
    fi
    total="$(printf '%s\n' "$hits" | wc -l | tr -d ' ')"
    # 逐处检查：只要有一处不是 canonical 就点名（守卫是按「每一处」判的）
    while IFS= read -r line; do
        [ -z "$line" ] && continue
        if ! printf '%s' "$line" | grep -qE "(^|[^0-9])$CANON([^0-9]|$)"; then
            bad_line="$line"
            break
        fi
    done <<< "$hits"
    if [ -z "$bad_line" ]; then
        echo "  ✅ $rel $label = $CANON（$total 处）"
    else
        echo "  ⚠️  $rel:${bad_line%%:*} $label 非 $CANON ⇒ 守卫会红/静默漂移，需人工改（共 $total 处）"
    fi
}
check_count "USAGE.md" "[0-9]+\s*个 per-skill 子目录" "per-skill 子目录计数"
check_count "README.md" "[0-9]+\s*个子技能" "子技能计数"
check_count "AGENTS.md" "[0-9]+\s*个子技能" "子技能计数"
check_count "AGENTS.md" "[0-9]+\s*SKILL\.md" "SKILL.md 计数"
check_count "docs/architecture/overview.md" "\*\*[0-9]+ skills\*\*" "skills 计数"
check_count "docs/architecture/skills-and-handoff.md" "ships [0-9]+ skills" "ships N skills"

# ---- 6. 契约测试子集 ---------------------------------------------------------
if [ "$WITH_TESTS" = "1" ] && [ -z "${BATS_TEST_FILENAME:-}" ]; then
    echo "  ---- 契约测试子集 ----"
    ( cd "$PROJECT_ROOT" && bats tests/integration/test_skill_metadata_consistency.bats \
        tests/integration/test_doc_contracts.bats ) || FAIL=1
    ( cd "$PROJECT_ROOT" && python3 -m pytest tests/unit/test_doc_contracts.py \
        tests/unit/test_docs_consistency.py -q ) || FAIL=1
fi

if [ "$FAIL" = "0" ]; then
    echo "PASS"
    exit 0
fi
echo "FAIL"
exit 1
