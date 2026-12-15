#!/usr/bin/env bash
# planner-feedback 摘要 —— arch 与 planner 两个 skill 共用（避免跨 skill 复制）。
#
# 用法: planner_feedback_summary.sh [--label <prefix>] [project_root]
#
#   - 默认 project_root = $PROJECT_ROOT 或 git 顶层
#   - --label <prefix>: 给输出的每一行加前缀（stage exit 用 "Planner feedback:"）
#   - 双根仓（STATE_ROOT != project_root）显式 skip：`_lib/rdd_arch_status.py`
#     的 `_feedback_path` 只认 <project_root>/.rddf/state，在双根布局下会恒读空
#     （另案：planner-feedback-state-root-dual-root）
#   - 聚合源唯一：`rddf arch status`（不另写一份计数逻辑）
#   - 命令可被 RDDF_ARCH_STATUS_CMD 覆盖（测试用桩注入）
#   - fail-open：CLI 不可用时静默退出 0（诊断面不该阻断阶段流程）
set -uo pipefail

LABEL=""
ROOT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --label)
      LABEL="${2:-}"
      shift 2 || shift
      ;;
    --label=*)
      LABEL="${1#--label=}"
      shift
      ;;
    *)
      ROOT="$1"
      shift
      ;;
  esac
done

if [ -z "$ROOT" ]; then
  ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
fi

if [ -n "${STATE_ROOT:-}" ] && [ "$STATE_ROOT" != "$ROOT" ]; then
  echo "Planner feedback: skipped (dual-root repo: STATE_ROOT != PROJECT_ROOT)" >&2
  exit 0
fi

CMD="${RDDF_ARCH_STATUS_CMD:-rddf arch status}"
# $CMD is a command *string* ("rddf arch status" = two words) ⇒ it must be
# expanded unquoted (SC2086); "$@" would run this helper's own arguments.
# shellcheck disable=SC2086
OUT=$($CMD --project-root "$ROOT" 2>/dev/null) || true

if [ -z "$OUT" ]; then
  exit 0
fi

if [ -n "$LABEL" ]; then
  printf '%s\n' "$OUT" | while IFS= read -r line; do
    [ -z "$line" ] && continue
    printf '%s %s\n' "$LABEL" "$line"
  done
else
  printf '%s\n' "$OUT"
fi

exit 0
