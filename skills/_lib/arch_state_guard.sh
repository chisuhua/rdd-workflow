#!/usr/bin/env bash
# skills/_lib/arch_state_guard.sh
#
# state-only 入口（write_arch_handoff / run_arch_quality_report）的形态守卫。
# ADR-0066 Decision 2：
#   - change worktree（<state_root>/.rddf/wt/ 前缀，或 linked worktree 且 branch
#     openspec/*，或 linked worktree 且树内有同名 openspec/changes/<c>）⇒ 拒绝（无例外）
#   - 持久 linked worktree ⇒ 放行（由调用方把 state 归一到 canonical）
#   - state_root 既不是 canonical 又没开 RDDF_ALLOW_WORKTREE_STATE ⇒ 拒绝
#   - fail-open：git / 路径不可得 ⇒ 放行（诊断型守卫，不是安全门）
#
# 导出：arch_state_entry_guard <artifact_root> <state_root> <tool_root>
#   返回 0 = 放行，3 = 拒绝（消息已打到 stderr，含固定 token）

# _arch_state_refuse <token> <message>
_arch_state_refuse() {
  local token="$1" msg="$2"
  printf '❌ state-only 阶段入口拒绝执行：%s（%s）；请 cd %s 后重跑，或显式设置 PROJECT_ROOT/STATE_ROOT\n' \
    "$msg" "$token" "${ARCH_GUARD_MAIN:-<主仓>}" >&2
}

arch_state_entry_guard() {
  local artifact_root="${1:-}" state_root="${2:-}" tool_root="${3:-}"
  [ -n "$artifact_root" ] && [ -n "$state_root" ] || return 0
  command -v git >/dev/null 2>&1 || return 0

  # canonical 主仓根（submodule ⇒ 自身根，worktree ⇒ 主仓）
  local main=""
  main="$(bash -c 'source "$1/_lib/worktree.sh" 2>/dev/null; main_repo_root' _ "$tool_root" 2>/dev/null)" || main=""
  [ -n "$main" ] || return 0
  main="$(cd "$main" 2>/dev/null && pwd -P)" || return 0
  ARCH_GUARD_MAIN="$main"

  # ── 判据 1：change worktree 路径前缀（无例外）──────────────────────────
  case "$artifact_root/" in
    "$main"/.rddf/wt/*)
      _arch_state_refuse "change worktree" "cwd 位于项目 change worktree"
      return 3
      ;;
  esac

  # ── 判据 2/3：仅当 cwd 是 linked worktree 时生效（防主仓 openspec 分支误拒）──
  if [ "$artifact_root" != "$main" ]; then
    local branch=""
    branch="$(git -C "$artifact_root" rev-parse --abbrev-ref HEAD 2>/dev/null)" || branch=""
    case "$branch" in
      openspec/*)
        _arch_state_refuse "change worktree" "cwd 是 change 分支工作树（$branch）"
        return 3
        ;;
    esac
    local change="${branch#openspec/}"
    if [ -n "$branch" ] && [ -d "$artifact_root/openspec/changes/$change" ]; then
      _arch_state_refuse "change worktree" "cwd 树内有同名 openspec/changes/$change"
      return 3
    fi
  fi

  # ── state_root 必须是 canonical（除非显式允许就地）─────────────────────
  if [ "$state_root" != "$main" ]; then
    if [ "${RDDF_ALLOW_WORKTREE_STATE:-}" = "1" ]; then
      return 0
    fi
    _arch_state_refuse "state root is not canonical" "state_root=$state_root"
    return 3
  fi

  return 0
}
