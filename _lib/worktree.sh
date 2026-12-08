# skills/_lib/worktree.sh
# Git worktree helpers extracted from guide.md, guide-ship.md, status.md, execute.md
# These were duplicated across 5+ files (DRY violation, also P1-14 prerequisite).
#
# Usage:
#   source skills/_lib/worktree.sh
#   path=$(wt_path_for_branch "test-change")
#   default=$(find_default_branch)
#   main=$(main_repo_root)

# wt_path_for_branch <branch>
#   Returns absolute path of worktree for given branch, or empty string if not found
#   Example: wt_path_for_branch "test-change" -> "/abs/path/.rddf/wt/test-change"
#   Uses `git worktree list --porcelain` (one record per worktree, key/value pairs)
#   to avoid fragile whitespace parsing of the human-readable default format.
wt_path_for_branch() {
  local branch="${1:-}"
  [[ -z "$branch" ]] && return 1
  git worktree list --porcelain 2>/dev/null | \
    awk -v br="refs/heads/openspec/$branch" '
      /^worktree[[:space:]]/ { path = $2 }
      /^branch[[:space:]]/ && $2 == br { print path; exit }
    '
}

# find_default_branch
#   Returns the default branch name (main, master, develop, etc.)
#   Reads from refs/remotes/origin/HEAD if available, falls back to probing
#   well-known default branch names in the MAIN repo (not the worktree).
#   Never returns the worktree's own openspec/<name> branch.
#   Used by archive/cleanup helpers that need a base ref.
#   P0-fix (general-harden-doc-consistency): previous fallback `git rev-parse
#   --abbrev-ref HEAD` returned the worktree branch when called from inside
#   a worktree, causing archive_change to self-merge.
find_default_branch() {
  local branch
  branch=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@.*/@@')
  if [[ -n "$branch" ]]; then
    echo "$branch"
    return
  fi

  # Fallback: probe well-known default branch names in the MAIN repo.
  # `main_repo_root` is defined later in this file; bash resolves at call time.
  local main_root
  main_root=$(main_repo_root)
  for candidate in main master develop trunk; do
    if git -C "$main_root" rev-parse --verify --quiet "refs/heads/$candidate" >/dev/null 2>&1; then
      echo "$candidate"
      return
    fi
  done

  # Last resort: init.defaultBranch config, or current branch in main repo.
  branch=$(git config --get init.defaultBranch 2>/dev/null || git -C "$main_root" rev-parse --abbrev-ref HEAD 2>/dev/null)
  echo "$branch"
}

# main_repo_root
#   Returns absolute path of the MAIN repository root (NOT the worktree root).
#   When called from main repo: returns the main repo path.
#   When called from a worktree: returns the main repo path.
#   When called from a git submodule: returns the submodule's own working tree
#   root (NEW: submodule-aware, ADR-0033 / submodule-aware-project-root).
#   Falls back to pwd if git is not available.
#   Uses `git rev-parse --git-common-dir` (shared .git dir across worktrees),
#   which is the canonical worktree-safe replacement for `--show-toplevel`.
#   Submodule detection: `git rev-parse --show-superproject-working-tree`
#   returns non-empty in submodule context; we use `--show-toplevel` which
#   correctly returns the submodule's own root (NOT the superproject's).
#   P0-8: ensures STATE_FILE writes to main repo's .rddf/state/, not worktree's.
main_repo_root() {
  # Submodule-aware priority branch (ADR-0033, submodule-aware-project-root).
  # In a submodule, --git-common-dir returns the superproject's .git/modules/<name>
  # which would resolve to the WRONG directory. Detect early and use --show-toplevel.
  local superproject
  superproject=$(git rev-parse --show-superproject-working-tree 2>/dev/null) || superproject=""
  if [ -n "$superproject" ]; then
    git rev-parse --show-toplevel 2>/dev/null || { pwd; return; }
    return
  fi

  # Original worktree / main-repo logic (preserved for P0-8 contract).
  local common_dir
  common_dir=$(git rev-parse --git-common-dir 2>/dev/null) || { pwd; return; }
  case "$common_dir" in
    /*) ;;
    *) common_dir="$(pwd)/$common_dir" ;;
  esac
  case "$common_dir" in
    */.git) dirname "$common_dir" ;;
    */.git/worktrees/*) dirname "$(dirname "$common_dir")" ;;
    *) dirname "$common_dir" ;;
  esac
}

# guard_stage_script_cwd
#   上游阶段入口（P0 / P1 / P1.5 / planner entry / planner exit）的 fail-loud 守卫。
#   这 5 个入口用 `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"`：cwd 不是项目根时，它们会把
#   `.rddf/state/**` 写进错误的位置（linked worktree ⇒ gitignored 副本，主仓永远读不到；
#   主仓子目录 ⇒ 源码树里长出一棵 `.rddf/`，且 `task_count=None` 让执行模式判定
#   fail-closed 到 worktree）—— 且不报错。本守卫把「静默」变成「响亮」：拒绝执行，
#   并给出可执行的 main 根路径。
#   返回：0 = 放行；3 = 拒绝（消息已打到 stderr）。
#   判据 = **cwd 身份必须是项目根**（两侧都归一为物理路径再比较）：
#     1. `pwd -P` != `--show-toplevel` 的物理路径 ⇒ 子目录（主仓或 worktree）⇒ 拒绝，
#        理由 token `subdirectory of the project root`；
#     2. cwd == toplevel 但 `--absolute-git-dir` != 归一后的 `--git-common-dir`
#        ⇒ linked worktree 根 ⇒ 拒绝，理由 token `linked worktree`。
#   与 Python 侧 `_lib/cli/__main__.py::_is_in_worktree` 的关系：**相关但不等价** ——
#   Python 只回答「是否 linked worktree」，本守卫**额外拒绝主仓子目录**。
#   fail-open（一律放行）：显式 PROJECT_ROOT、submodule、git / 路径不可得、bare、
#   cwd 已删除。`--separate-git-dir` / `GIT_DIR`+`GIT_WORK_TREE` 下 cwd == toplevel
#   且 git-dir == common-dir ⇒ 放行（不得假阳）。
#   ⚠ 不用 `--show-toplevel` 单独判 worktree：它判不出「主仓 vs worktree」。
guard_stage_script_cwd() {
  [ -n "${PROJECT_ROOT:-}" ] && return 0
  command -v git >/dev/null 2>&1 || return 0

  local super
  super=$(git rev-parse --show-superproject-working-tree 2>/dev/null) || super=""
  [ -n "$super" ] && return 0

  local physical_cwd toplevel toplevel_phys reason=""
  physical_cwd=$(cd "$(pwd)" 2>/dev/null && pwd -P) || return 0
  toplevel=$(git rev-parse --show-toplevel 2>/dev/null) || return 0
  [ -n "$toplevel" ] || return 0
  toplevel_phys=$(cd "$toplevel" 2>/dev/null && pwd -P) || return 0

  if [ "$physical_cwd" != "$toplevel_phys" ]; then
    reason="subdirectory of the project root"
  else
    local git_dir common_dir
    git_dir=$(git rev-parse --absolute-git-dir 2>/dev/null) || return 0
    # `--git-common-dir` 在主仓子目录里返回相对路径（`../.git`）⇒ 必须归一，
    # 否则会与绝对形态的 git-dir 比较不等 ⇒ 子目录假阳。
    common_dir=$(cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P) || return 0
    [ -n "$git_dir" ] && [ -n "$common_dir" ] || return 0
    [ "$git_dir" = "$common_dir" ] && return 0
    reason="linked worktree"
  fi

  local main_root
  main_root=$(main_repo_root)
  printf '❌ 本脚本必须在项目根运行：cwd=%s（%s）；请 cd %s 后重跑，或显式设置 PROJECT_ROOT=%s（本脚本读 PROJECT_ROOT，不读 RDDF_PROJECT_ROOT）\n' \
    "$(pwd)" "$reason" "$main_root" "$main_root" >&2
  return 3
}
