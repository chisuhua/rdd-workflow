# skills/_lib/archive.sh
# Archive helpers extracted from status.md Mode C and guide-ship.md Phase 3
# These were duplicated across 2 files (DRY violation, P1-14).
#
# Usage:
#   source skills/_lib/archive.sh
#   archive_change "test-change"
#
# Functions exported:
#   - check_worktree_commits <name>
#       Pre-merge check (T20): exit 0 if worktree branch has new commits vs
#       default branch, exit 1 if zero new commits.
#
#   - verify_merge_result <before_sha> <after_sha>
#       Post-merge check: if HEAD did not change but branch is not an
#       ancestor of HEAD, raise an error (silent no-op merge bug).
#
#   - switch_to_default_branch <main_root> <default_branch>
#       cd to main_root and checkout default_branch. Returns 0 on
#       success, 1 on failure with an error message.
#
#   - merge_feature_branch <main_root> <branch> <default_branch> <name>
#       Merge <branch> into <default_branch> at <main_root>. Uses
#       --ff-only when the feature branch has not diverged from
#       default, --no-ff when it has (creates a merge commit).
#       Returns 0 on success, 1 on any merge failure.
#
#   - cleanup_worktree_and_branch <name> <main_root> <wt_path> <branch>
#       Remove the worktree at <wt_path> and delete the feature
#       <branch>. Honors FORCE_BRANCH_DELETE=yes for `git branch -D`
#       fallback when -d fails (worktree branch not fully merged).
#       Returns 0 on success, 1 when -d fails and FORCE_BRANCH_DELETE
#       is not 'yes'.
#
#   - lightweight_branch_prepare <main_root> <branch> <default_branch>
#       Make the implementation branch exist (starting at the default branch
#       tip) and check the main repo out onto it. 0 = ready, 1 = fail closed
#       (the branch exists but points elsewhere), 2 = environment error.
#
#   - lightweight_commit_ownership_check <main_root> <branch> <default_branch>
#       Is the implementation committed to the branch? 0 = yes, 1 = no (with
#       a copy-pasteable commit command).
#
#   - archive_change <name>
#       Full archive flow: pre-check → merge (ff-only or no-ff) → verify
#       → openspec archive → worktree/branch cleanup → auto-commit of
#       archive file moves (via commit_archive_moves). The openspec CLI
#       call is kept inline (not a helper) because it is CLI, not
#       library code.
#
#   - commit_archive_moves <name> <main_root>
#       Stage + commit the 3 path trio created by `openspec archive
#       <name>`: the deleted active change dir, the new
#       archive/<date>-<name>/ dir, and the new main spec dir.
#       Honors SKIP_ARCHIVE_AUTO_COMMIT=yes (opt-out).
#       Idempotent: when working tree is clean (already committed),
#       exits 0 with no commit.
#       Returns 0 on success or skipped, 1 on commit failure (after
#       git reset HEAD to clean up the index).
#
#   - mark_iteration_archived <name> <main_root>
#       Update .rddf/state/iteration.json to mark <name> as archived.
#       Best-effort: failure does NOT propagate (we don't want a stale
#       iteration file to break an otherwise successful archive).
#       Returns 0 always.
#
# Helpers required (provided by skills/_lib/worktree.sh):
#   - wt_path_for_branch <name>
#   - find_default_branch
#   - main_repo_root

# Source worktree.sh for wt_path_for_branch + find_default_branch.
# Use a self-discovery approach so this file is testable from any cwd.
_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"
if [ -f "$_LIB_DIR/worktree.sh" ]; then
  # shellcheck source=/dev/null
  source "$_LIB_DIR/worktree.sh"
fi

# Source post-archive cleanup hook (post-archive-cleanup-hook)
if [ -f "$_LIB_DIR/post_archive_cleanup.sh" ]; then
  # shellcheck source=/dev/null
  source "$_LIB_DIR/post_archive_cleanup.sh"
fi

# check_worktree_commits <name>
#   Returns 0 if the worktree branch has new commits vs the default branch.
#   Returns 1 if the worktree branch is missing OR has zero new commits.
#   Prints a warning to stdout when returning 1 (so callers can use it
#   either as a guard with `if` or as a plain check).
#
#   Origin: T20 pre-merge commit check, originally embedded in
#   guide-ship.md:447-459. Promoted to a shared helper so status.md
#   Mode C and guide-ship.md Phase 3 can both call it.
check_worktree_commits() {
  local name="${1:-}"
  [[ -z "$name" ]] && { echo "❌ 需要 change 名称"; return 1; }

  local default_branch branch new_commits
  default_branch=$(find_default_branch)
  branch="openspec/$name"

  # If the branch itself does not exist, treat as "no new commits".
  if ! git rev-parse --verify "$branch" >/dev/null 2>&1; then
    echo "❌ 分支 $branch 不存在"
    return 1
  fi

  new_commits=$(git rev-list --count "$default_branch..$branch" 2>/dev/null || echo 0)
  if [ "$new_commits" -eq 0 ]; then
    echo "❌ worktree 分支无新提交,无需 merge"
    echo "   可能 execute 未运行或无代码变更"
    return 1
  fi

  # Echo count so callers can also see how many commits will be merged.
  echo "$new_commits"
  return 0
}

# check_tasks_completion <name> <main_root>
#   Reads <main_root>/openspec/changes/<name>/tasks.md and reports the
#   checkbox completion ratio. Honors STRICT_TASKS_GATE (blocks when
#   ratio < 100%) and SKIP_TASKS_GATE (bypass). Default = warning only.
#   Missing tasks.md or 0 tasks = no-op (return 0).
#
#   Origin: enforce-tasks-completion-before-archive proposal. Pairs
#   with check_worktree_commits as the second pre-merge safety net.
check_tasks_completion() {
  local name="${1:-}"
  local main_root="${2:-}"
  [[ -z "$name" || -z "$main_root" ]] && return 0

  if [ "${SKIP_TASKS_GATE:-no}" = "yes" ]; then
      echo "[SKIP] tasks gate skipped (SKIP_TASKS_GATE=yes)" >&2
      return 0
  fi

  local tasks_md="$main_root/openspec/changes/$name/tasks.md"
  if [[ ! -f "$tasks_md" ]]; then
      echo "[INFO] no tasks.md for $name, skipping completion check" >&2
      return 0
  fi

  local done_count open_count total_count pct
  done_count=$(grep -cE '^- \[[xX]\]' "$tasks_md" 2>/dev/null | head -n1)
  done_count=${done_count:-0}
  [[ "$done_count" =~ ^[0-9]+$ ]] || done_count=0
  open_count=$(grep -cE '^- \[ \]' "$tasks_md" 2>/dev/null | head -n1)
  open_count=${open_count:-0}
  [[ "$open_count" =~ ^[0-9]+$ ]] || open_count=0
  total_count=$(( done_count + open_count ))
  if [ "$total_count" -eq 0 ]; then
      echo "[INFO] tasks.md for $name has 0 checkboxes, skipping completion check" >&2
      return 0
  fi
  pct=$(( done_count * 100 / total_count ))

  echo "📋 tasks completion: $done_count/$total_count (${pct}%)"

  if [ "$pct" -lt 100 ]; then
      if [ "${STRICT_TASKS_GATE:-no}" = "yes" ]; then
          echo "❌ STRICT_TASKS_GATE: tasks incomplete $done_count/$total_count (${pct}%)" >&2
          return 1
      fi
      echo "⚠️ tasks incomplete (warning, set STRICT_TASKS_GATE=yes to block): $done_count/$total_count (${pct}%)" >&2
  fi
  return 0
}

# verify_merge_result <before_sha> <after_sha>
#   Returns 0 if HEAD changed (merge produced new commits), OR if the
#   worktree branch is already an ancestor of HEAD (legitimate no-op).
#   Returns 1 if HEAD did not change AND the worktree branch is NOT an
#   ancestor of HEAD (silent merge failure).
#
#   <before_sha>/<after_sha> are HEAD revisions captured before and after
#   the merge call. <name> is the change name used for the ancestor check.
#
#   Origin: P0 FIX post-merge verification, originally in
#   guide-ship.md:480-509. Promoted to a shared helper.
verify_merge_result() {
  local before_sha="${1:-}" after_sha="${2:-}" name="${3:-}"
  [[ -z "$before_sha" || -z "$after_sha" || -z "$name" ]] && {
    echo "❌ verify_merge_result 需要 before/after sha + name"
    return 1
  }

  if [ "$before_sha" != "$after_sha" ]; then
    # HEAD changed — merge produced new commits. Success.
    return 0
  fi

  # HEAD did not change. If the worktree branch is already an ancestor
  # of HEAD, the merge was a legitimate no-op (nothing to do).
  if git merge-base --is-ancestor "openspec/$name" HEAD 2>/dev/null; then
    echo "⚠️  merge 完成但无新 commit（change 分支已是 HEAD 的祖先）"
    return 0
  fi

  # HEAD did not change AND the branch is not an ancestor. Real failure.
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo "❌ Merge 验证失败！"
  echo ""
  echo "  可能原因："
  echo "  1. worktree 分支没有新提交"
  echo "  2. 新提交没有在预期文件中"
  echo ""
  echo "  请检查："
  echo "  - worktree 分支历史："
  echo "    git log openspec/$name --oneline -5"
  echo "  - 诊断："
  echo "    git log openspec/$name --stat --name-only | head -30"
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  return 1
}

# switch_to_default_branch <main_root> <default_branch>
#   cd to main_root and git checkout default_branch. Returns 0 on
#   success, 1 on failure with an error message echoing the bad
#   branch name. Caller is expected to have validated that
#   <main_root> is an existing directory.
#
#   Origin: archive.sh step 3 — main_repo checkout, originally
#   inline in archive_change. Promoted to a shared helper so the
#   switch step can be exercised in isolation from the full
#   archive flow.
switch_to_default_branch() {
  local main_root="${1:-}" default_branch="${2:-}"
  [[ -z "$main_root" || -z "$default_branch" ]] && return 1

  (cd "$main_root" && git checkout "$default_branch" 2>/dev/null) || {
    echo "❌ 无法切换到默认分支 $default_branch"
    return 1
  }
}

# _merge_untracked_conflict_check <main_root> <branch> <default_branch>
#   Read-only preflight for the worktree-archive merge: an untracked file in
#   the main repo that the branch also carries in its diff makes git refuse the
#   merge ("The following untracked working tree files would be overwritten by
#   merge"). Surfaces the conflict BEFORE git runs, with an actionable hint.
#
#   Conflict set (single formula):
#     git -C main ls-files --others --exclude-standard
#       ∩ git -C main diff --name-only <default_branch>..<branch>
#
#   Returns:
#     0 = no conflict — or cannot decide (not a git repo / ref missing /
#         diff failed) → degrade/allow, never a false refusal
#     1 = conflict found — prints each path (quoted) + one guidance line
#
#   Read-only: deletes / moves / backs up nothing (fail-closed — git refuses a
#   content-identical untracked file too, so we refuse it here as well).
_merge_untracked_conflict_check() {
  local main_root="${1:-}" branch="${2:-}" default_branch="${3:-}"
  [[ -z "$main_root" || -z "$branch" || -z "$default_branch" ]] && return 0

  git -C "$main_root" rev-parse --git-dir >/dev/null 2>&1 || return 0
  # Detached / unborn HEAD in the main repo → cannot determine the merge
  # context → degrade/allow (never a false refusal).
  git -C "$main_root" symbolic-ref --quiet --short HEAD >/dev/null 2>&1 || return 0
  git -C "$main_root" rev-parse --verify --quiet "refs/heads/$branch" >/dev/null 2>&1 || return 0
  git -C "$main_root" rev-parse --verify --quiet "refs/heads/$default_branch" >/dev/null 2>&1 || return 0

  local untracked branch_diff conflicts
  untracked=$(git -C "$main_root" ls-files --others --exclude-standard 2>/dev/null) || return 0
  branch_diff=$(git -C "$main_root" diff --name-only "$default_branch..$branch" 2>/dev/null) || return 0
  [[ -z "$untracked" || -z "$branch_diff" ]] && return 0

  conflicts=$(comm -12 <(printf '%s\n' "$untracked" | sort -u) <(printf '%s\n' "$branch_diff" | sort -u) 2>/dev/null) || return 0
  [[ -z "$conflicts" ]] && return 0

  local change_name="${branch#openspec/}"
  echo "❌ merge 预检：主仓存在会被 '$branch' 合并覆盖的未跟踪文件（fail-closed，不自动删除/移动）"
  local p
  while IFS= read -r p; do
    [[ -z "$p" ]] && continue
    case "$p" in
      "openspec/changes/${change_name}/"*|".rddf/plans/${change_name}.md")
        echo "   - \"$p\"（change 产物）"
        ;;
      *)
        echo "   - \"$p\"（其它未跟踪 —— 不要代删）"
        ;;
    esac
  done <<< "$conflicts"
  echo "   处置：先备份 / 移走 / 删除本地副本后重跑 merge（预检只读，不改动任何文件）"
  return 1
}

# merge_feature_branch <main_root> <branch> <default_branch> <name>
#   Merge <branch> into <default_branch> at <main_root>. Uses
#   --ff-only when the feature branch has not diverged from default
#   (merge_base == main_tip), --no-ff when it has (creates a merge
#   commit tagged with the change name). Returns 0 on success, 1 on
#   any merge failure.
#
#   Origin: archive.sh step 4 — divergence probe plus ff-only/no-ff
#   branch, originally inline in archive_change. Promoted to a
#   shared helper.
merge_feature_branch() {
  local main_root="${1:-}" branch="${2:-}" default_branch="${3:-}" name="${4:-}"
  [[ -z "$main_root" || -z "$branch" || -z "$default_branch" || -z "$name" ]] && return 1

  # Untracked-file preflight BEFORE git merge: refuse with an actionable
  # diagnosis instead of git's opaque "would be overwritten" error. A refusal
  # stops here, so no MERGE_HEAD is created.
  if ! _merge_untracked_conflict_check "$main_root" "$branch" "$default_branch"; then
    echo "❌ merge 中止：未执行 git merge（先处理上面的未跟踪冲突）"
    return 1
  fi

  (cd "$main_root" && {
    local merge_base main_tip
    merge_base=$(git merge-base "$branch" "$default_branch" 2>/dev/null)
    main_tip=$(git rev-parse "$default_branch" 2>/dev/null)
    if [ "$merge_base" = "$main_tip" ]; then
      git merge --ff-only "$branch" || {
        echo "❌ merge 失败 (--ff-only)"
        # TOCTOU fallback: a conflict may have appeared after the preflight.
        _merge_untracked_conflict_check "$main_root" "$branch" "$default_branch" || true
        return 1
      }
      echo "✅ Fast-forward merge 到 $default_branch 完成"
    else
      echo "⚠️ Worktree 分支已落后于 $default_branch，创建 merge commit"
      git merge --no-ff "$branch" -m "merge: $name change" || {
        echo "❌ merge 失败 (--no-ff)"
        # TOCTOU fallback: re-run the preflight and print the same diagnosis.
        _merge_untracked_conflict_check "$main_root" "$branch" "$default_branch" || true
        return 1
      }
    fi
  }) || return 1
}

# archive_premerge_check <main_root> <branch> <default_branch> [wt_path]
#   The "trunk gate" (ADR-0061): decide whether the implementation branch has
#   landed in the default branch. The archive NEVER merges for you — it only
#   decides, and refuses loudly when the code is not in the trunk.
#
#   Returns:
#     0 = merged (or content-equivalent) → allow
#     1 = not merged → actionable refusal
#     2 = cannot decide → allow + explicit warning (never a false refusal)
#
#   Judgment order (each step's return value is documented in ADR-0061):
#     (0a) is <main_root> a git repo? no → 2 (cannot decide → allow + warning)
#     (0)  branch ref exists?  no  → 1 (fail closed, like verifier-lifecycle)
#     (1)  worktree dirty?    yes → 1 (uncommitted work dies with the worktree)
#     (2)  is-ancestor?       yes → 0
#     (3)  content-equivalent (patch-id via `git cherry`) → 0 + warning
#     (4)  not merged         → 1 (refuse: the commits are still on the branch)
#     (5)  otherwise          → 2 (cannot decide → allow + warning)
#
#   (0a) is a PRECONDITION of (0): "the branch does not exist" and "this is
#   not a repository" are different statements — a non-repository must not be
#   reported as "the branch was deleted by the last archive's cleanup".
#
#   The CALLER must consume the three states separately: 0 → allow, 1 → refuse,
#   2 → allow + warning. Folding them with `if ! cmd` turns state 2 into a
#   refusal (ADR-0061 V-14).
#
#   Opt-in: ARCHIVE_ALLOW_UNMERGED=yes + RDDF_ARCHIVE_UNMERGED_REASON (non-empty)
#   covers every refusal state and leaves a bypass-audit record. It must NOT be
#   combined with FORCE_BRANCH_DELETE=yes (that combination deletes the code).
#   wt_path is optional: pass "" when there is no worktree (lightweight mode) —
#   in that case the "dirty" check is skipped, because `git status` in the main
#   repo sees unrelated changes and would misattribute them to this change.
archive_premerge_check() {
  local main_root="${1:-}" branch="${2:-}" default_branch="${3:-}" wt_path="${4:-}"
  [[ -z "$main_root" || -z "$branch" ]] && return 2

  local change_name="${branch#openspec/}"

  # (0a) Precondition: is <main_root> a git repository at all? A
  # non-repository is (5) "cannot decide" — it must NOT land in (0), whose
  # message ("the branch does not exist, maybe the last archive deleted it")
  # would be a different and misleading statement.
  if ! git -C "$main_root" rev-parse --git-dir >/dev/null 2>&1; then
    echo "⚠️  archive_premerge_check: '$main_root' 不是 git 仓库（无法判定是否已合入 → 放行）"
    return 2
  fi

  # (0) Existence check — MUST run before (2)/(3): when the ref is missing,
  # those commands "fail", which would be read as (5) "cannot decide".
  if ! git -C "$main_root" rev-parse --verify --quiet "refs/heads/$branch" >/dev/null 2>&1; then
    echo "❌ archive_premerge_check: 实现分支 '$branch' 不存在（可能已被上一次归档的 cleanup 删除）"
    echo "   找回路径：git reflog 找到该分支的历史 tip → git branch '$branch' <sha>"
    if _premerge_refuse "$branch" "$change_name" "$main_root" "missing" "$wt_path"; then
      return 0
    fi
    return 1
  fi

  # (1) Uncommitted work in the worktree — only when a real worktree is given.
  if [ -n "$wt_path" ] && [ "$wt_path" != "/" ] && [ "$wt_path" != "$main_root" ]; then
    local dirty
    # --untracked-files=all: by default git collapses an untracked directory
    # into a single `?? openspec/` entry, which cannot be excluded precisely.
    dirty=$(git -C "$wt_path" status --porcelain --untracked-files=all 2>/dev/null \
      | grep -vE "^(\?\? )?(openspec/changes/${change_name}/|\.rddf/plans/)" || true)
    if [ -n "$dirty" ]; then
      echo "❌ archive_premerge_check: worktree 内有未提交的改动（会随 worktree 清理丢失）"
      if _branch_has_new_commits "$main_root" "$branch" "$default_branch"; then
        # The branch already carries commits → two steps: commit the leftovers,
        # then merge. Only the commit command would let the uncommitted part
        # die with the worktree cleanup (the very failure this gate exists
        # to prevent).
        echo "   两步：① 先提交：git -C '$wt_path' add -A && git -C '$wt_path' commit -m '...'"
        echo "        ② 再合入：git -C '$main_root' merge --no-ff '$branch'"
      else
        # No commits on the branch yet → nothing to merge; committing is the
        # only action that can unblock the archive.
        echo "   先提交：git -C '$wt_path' add -A && git -C '$wt_path' commit -m '...'"
        echo "        （该分支目前没有新提交 ⇒ 提交之后才谈得上合入）"
      fi
      if _premerge_refuse "$branch" "$change_name" "$main_root" "dirty" "$wt_path"; then
        return 0
      fi
      return 1
    fi
  fi

  # (2) Already merged.
  if git -C "$main_root" merge-base --is-ancestor "$branch" "$default_branch" 2>/dev/null; then
    return 0
  fi

  # (3) Content-equivalent (patch-id level). NOT `git diff --quiet`: that
  # compares two TREES, so any unrelated commit on the default branch makes
  # them differ and a squash-merged change would be locked out forever.
  local cherry
  if ! cherry=$(git -C "$main_root" cherry "$default_branch" "$branch" 2>/dev/null) \
     || [ -z "$cherry" ]; then
    # (5) Cannot decide → allow + explicit warning.
    echo "⚠️  archive_premerge_check: 无法判定 '$branch' 是否已合入 '$default_branch'（放行）"
    return 2
  fi
  if ! printf '%s\n' "$cherry" | grep -q '^+'; then
    echo "⚠️  archive_premerge_check: '$branch' 不是 '$default_branch' 的祖先，但内容已进主干（patch-id 等价）"
    return 0
  fi

  # (4) NOT merged → refuse. The implementation's commits are still on the
  # branch, and the worktree cleanup is about to delete them.
  echo "❌ archive_premerge_check: '$branch' 尚未合入 '$default_branch'"
  if _premerge_refuse "$branch" "$change_name" "$main_root" "unmerged" "$wt_path"; then
    return 0
  fi
  return 1
}

# _branch_has_new_commits <main_root> <branch> <default_branch>
#   Does the implementation branch carry commits that the default branch does
#   not have? Used to fork the dirty-worktree guidance (commit only vs commit
#   + merge). "Cannot tell" is treated as "no" — the caller then gives the
#   narrower (commit-only) advice, which never loses work.
_branch_has_new_commits() {
  local main_root="${1:-}" branch="${2:-}" default_branch="${3:-}"
  local n
  n=$(git -C "$main_root" rev-list --count "$default_branch..$branch" 2>/dev/null || echo "")
  case "$n" in
    ''|*[!0-9]*) return 1 ;;
    *) [ "$n" -gt 0 ] ;;
  esac
}

# lightweight_branch_prepare <main_root> <branch> <default_branch>
#   Make the implementation branch exist in <main_root>, starting at the
#   default branch tip, and check the main repo out onto it.
#
#   Returns:
#     0 = ready — the branch was created or reused, and the main repo is
#         checked out on it. The base sha (the default branch tip at
#         creation time) is printed as "base <sha>".
#     1 = fail-closed — the branch exists but points at other commits. The
#         caller MUST fall back to worktree mode and put the printed reason
#         into execution_mode_decision.reason.
#     2 = environment error — not a repository / the default branch is
#         missing / the checkout failed. The caller MUST fall back to
#         worktree mode as well.
#
#   Why the start point is EXPLICIT: a bare `git checkout -b` bases the
#   branch on whatever HEAD happens to be — the previous change's branch, or
#   a detached HEAD. Every later anchor (branch tip), merge-base and cherry
#   computation would then be relative to the wrong base, and the
#   "content-equivalent" judgment would compare two unrelated trees.
#
#   The three-tier policy for an EXISTING branch (deliberately explicit —
#   an ambiguous policy here is what produced the ghost branch):
#     ref missing                      → create it from the default tip
#     ref exists, tip == default tip   → reuse it (a previous round created
#                                        it but committed nothing)
#     ref exists, tip != default tip   → fail closed (1)
lightweight_branch_prepare() {
  local main_root="${1:-}" branch="${2:-}" default_branch="${3:-}"
  [[ -z "$main_root" || -z "$branch" || -z "$default_branch" ]] && {
    echo "lightweight: 参数不完整（main_root / branch / default_branch）"
    return 2
  }

  if ! git -C "$main_root" rev-parse --git-dir >/dev/null 2>&1; then
    echo "lightweight: '$main_root' 不是 git 仓库"
    return 2
  fi

  local default_tip
  default_tip=$(git -C "$main_root" rev-parse --verify --quiet "refs/heads/$default_branch" 2>/dev/null || echo "")
  if [ -z "$default_tip" ]; then
    echo "lightweight: 默认分支 '$default_branch' 不存在"
    return 2
  fi

  # Tier 1 — the ref does not exist: create it from the default tip.
  if ! git -C "$main_root" rev-parse --verify --quiet "refs/heads/$branch" >/dev/null 2>&1; then
    if ! git -C "$main_root" checkout -b "$branch" "$default_tip" >/dev/null 2>&1; then
      echo "lightweight: 创建分支 '$branch'（起点 $default_tip）失败"
      return 2
    fi
    echo "lightweight: 已创建分支 '$branch'（起点 $default_tip）"
    echo "base $default_tip"
    return 0
  fi

  # Tier 2 — the ref exists.
  local branch_tip
  branch_tip=$(git -C "$main_root" rev-parse --verify --quiet "refs/heads/$branch" 2>/dev/null || echo "")
  if [ "$branch_tip" != "$default_tip" ]; then
    echo "lightweight: 同名分支 '$branch' 已存在且指向其它提交（$branch_tip != $default_tip）"
    return 1
  fi

  # Tier 3 — the ref exists at the default tip: reuse it.
  if ! git -C "$main_root" checkout "$branch" >/dev/null 2>&1; then
    echo "lightweight: 切换到 '$branch' 失败（分支可能已被其它 worktree 占用）"
    return 2
  fi
  echo "lightweight: 复用分支 '$branch'（起点 $default_tip）"
  echo "base $default_tip"
  return 0
}

# lightweight_commit_ownership_check <main_root> <branch> <default_branch> [base_sha]
#   Is the implementation actually COMMITTED to <branch>?
#
#   Same semantics as the worktree path's check_worktree_commits, but
#   branch-based: the lightweight path has no worktree, and the main repo's
#   dirty files may belong to ANOTHER change — `git status` there would be
#   a false refusal, and its guidance would push the user to commit other
#   people's work.
#
#   <base_sha> is the default branch tip recorded by P2 at branch creation
#   (execution_mode_decision.branch_base_sha). It makes "was anything ever
#   committed?" exact:
#     branch tip == base     → nothing was committed → REFUSE (empty shell:
#                              the verification anchor would point at a commit
#                              that does not contain this change's work, and
#                              the archive would report success with the
#                              implementation still uncommitted)
#     branch tip != base     → committed (and if it was merged manually, this
#                              still holds — merging does not rewind the ref)
#
#   Without a recorded base (handoffs written before this landed) the
#   commit count decides: `git rev-list --count <default>..<branch> > 0`.
#
#   No auto-commit: `git add -A` would sweep the agent's unrelated changes
#   into the commit.
lightweight_commit_ownership_check() {
  local main_root="${1:-}" branch="${2:-}" default_branch="${3:-}" base_sha="${4:-}"
  [[ -z "$main_root" || -z "$branch" || -z "$default_branch" ]] && return 1

  local branch_tip
  branch_tip=$(git -C "$main_root" rev-parse --verify --quiet "refs/heads/$branch" 2>/dev/null || echo "")
  if [ -z "$branch_tip" ]; then
    echo "❌ lightweight: 实现分支 '$branch' 不存在"
    return 1
  fi

  local uncommitted=0
  if [ -n "$base_sha" ]; then
    [ "$branch_tip" = "$base_sha" ] && uncommitted=1
  else
    local n
    n=$(git -C "$main_root" rev-list --count "$default_branch..$branch" 2>/dev/null || echo "")
    case "$n" in
      ''|*[!0-9]*)
        echo "❌ lightweight: 无法判定 '$branch' 相对 '$default_branch' 的提交数"
        return 1
        ;;
    esac
    [ "$n" -gt 0 ] || uncommitted=1
  fi

  if [ "$uncommitted" -eq 0 ]; then
    return 0
  fi

  echo "❌ lightweight: '$branch' 上没有相对 '$default_branch' 的新提交（实现尚未提交到该分支）"
  echo "   提交命令（先切到实现分支，否则提交会落到默认分支上）："
  echo "     git -C '$main_root' checkout '$branch' && git -C '$main_root' add -A && git -C '$main_root' commit -m 'feat(<change>): ...'"
  echo "   （不会自动提交 —— 自动 add -A 会把其它改动一起提交）"
  return 1
}

# _premerge_refuse <branch> <change_name> <main_root> [kind] [wt_path]
#   Refusal path: honour the audited opt-in, otherwise refuse.
#   Returns 0 when the opt-in applies (caller should then allow the archive).
#
#   kind selects the guidance:
#     "unmerged" (default) → print the merge command
#     "missing"           → NO merge command (there is no branch to merge)
#     "dirty"             → NO merge command (the caller printed the
#                           commit / commit+merge steps itself)
_premerge_refuse() {
  local branch="${1:-}" change_name="${2:-}" main_root="${3:-}" kind="${4:-unmerged}" wt_path="${5:-}"
  if [ "${ARCHIVE_ALLOW_UNMERGED:-no}" = "yes" ]; then
    if [ -z "${RDDF_ARCHIVE_UNMERGED_REASON:-}" ]; then
      echo "❌ archive_premerge_check: ARCHIVE_ALLOW_UNMERGED=yes 需要 RDDF_ARCHIVE_UNMERGED_REASON（不放行）"
      return 1
    fi
    if [ "${FORCE_BRANCH_DELETE:-no}" = "yes" ]; then
      echo "❌ archive_premerge_check: ARCHIVE_ALLOW_UNMERGED=yes 不得与 FORCE_BRANCH_DELETE=yes 同时生效"
      echo "   （该组合 = 未合入的提交被永久删除）"
      return 1
    fi
    echo "⏭️  archive_premerge_check: 已显式放行未合入的分支 '$branch'（reason: $RDDF_ARCHIVE_UNMERGED_REASON）"
    if [ -f "$_LIB_DIR/bypass_audit.sh" ]; then
      # shellcheck source=/dev/null
      source "$_LIB_DIR/bypass_audit.sh"
      # The audit lands in the repository being archived (same place as the
      # other bypass records), not in whatever cwd the caller had.
      RDDF_PROJECT_ROOT="$main_root" \
        audit_bypass_log "ARCHIVE_ALLOW_UNMERGED" "$RDDF_ARCHIVE_UNMERGED_REASON" "$change_name" "archive-trunk-gate" || true
    fi
    return 0
  fi
  if [ "$kind" = "unmerged" ]; then
    echo "   合入命令：git -C '$main_root' merge --no-ff '$branch'"
    # The unmerged branch is NOT merged by the archive — the user runs the
    # merge by hand. Attach the same untracked-conflict preflight diagnosis
    # here so the manual merge does not hit git's opaque error either.
    local default_branch
    default_branch=$(cd "$main_root" 2>/dev/null && find_default_branch 2>/dev/null || true)
    if [ -n "$default_branch" ]; then
      _merge_untracked_conflict_check "$main_root" "$branch" "$default_branch" || true
    fi
  fi
  echo "   或显式放行：ARCHIVE_ALLOW_UNMERGED=yes + RDDF_ARCHIVE_UNMERGED_REASON='...'"
  return 1
}

# cleanup_worktree_and_branch <name> <main_root> <wt_path> <branch>
#   Remove the worktree at <wt_path> and delete the feature
#   <branch> in <main_root>. Honors FORCE_BRANCH_DELETE=yes for the
#   `git branch -D` fallback when -d fails (worktree branch not
#   fully merged). Skips the worktree remove when <wt_path> is
#   empty or "/" — and also when it IS the main repo (the main
#   worktree is listed by `git worktree list`, so a naive remove
#   would target the repository itself).
#
#   Returns (ADR-0061): 0 = all clean / 1 = branch kept (not merged and
#   FORCE_BRANCH_DELETE is not yes) / 2 = worktree residue left behind.
#   The success message is printed ONLY when the removal really happened —
#   it used to be printed unconditionally, i.e. the message could contradict
#   the disk.
#
#   Origin: archive.sh step 7 — worktree remove plus branch -d
#   (with FORCE_BRANCH_DELETE=yes -D fallback), originally inline
#   in archive_change. Promoted to a shared helper.
cleanup_worktree_and_branch() {
  local name="${1:-}" main_root="${2:-}" wt_path="${3:-}" branch="${4:-}"
  [[ -z "$main_root" || -z "$branch" ]] && return 1

  local cleanup_result=0

  if [ -n "$wt_path" ] && [ "$wt_path" != "/" ] && [ "$wt_path" != "$main_root" ]; then
    if (cd "$main_root" && git worktree remove "$wt_path" 2>/dev/null); then
      echo "✅ Worktree 已删除: $wt_path"
    else
      echo "⚠️  worktree remove 失败: $wt_path"
      # Three distinct failure states (ADR-0061):
      #   (a) not registered as a worktree → orphan directory
      #   (b) registered but remove failed → dirty tree / .nfs* placeholder
      #   (c) branch ref missing → not an "unmerged" situation
      if ! (cd "$main_root" && git worktree list --porcelain 2>/dev/null | grep -Fq "worktree $wt_path"); then
        echo "   该目录未注册为 worktree（孤儿目录）⇒ 手工清理：rm -rf '$wt_path'（或 git worktree prune）"
      else
        echo "   已注册但删除失败（工作区脏 / .nfs* 占位）⇒ 强制删除：git worktree remove --force '$wt_path'"
      fi
      cleanup_result=2
    fi
  fi

  if (cd "$main_root" && git branch -d "$branch" 2>/dev/null); then
    echo "✅ Branch 已删除: $branch"
  else
    echo "⚠️  Branch 有未合并的提交: $branch"
    if [ "${FORCE_BRANCH_DELETE:-no}" = "yes" ]; then
      (cd "$main_root" && git branch -D "$branch" 2>/dev/null) || true
      echo "⚠️  Branch 强制删除(因 FORCE_BRANCH_DELETE=yes)"
    else
      echo "❌ Branch 删除取消。设置 FORCE_BRANCH_DELETE=yes 重试"
      # A kept branch does NOT overwrite a worktree residue (2 wins).
      [ "$cleanup_result" -eq 2 ] || cleanup_result=1
    fi
  fi
  return $cleanup_result
}

# verifier_contract_check <change_name> [project_root]
#   Returns 0 if change has passing (or audited bypassed) verification record
#   bound to the current openspec/<change> branch tip, with no failed AC in
#   the canonical verdict cache. Returns 1 otherwise.
#   Honors SKIP_RDD_VERIFIER (audited bypass) and FEATURE_ARCHIVE_GATE=hard.
#   Per fix-rdd-verifier-lifecycle-dashboard Tasks 11-14.
#
#   When iteration.json has NO verification metadata for the change,
#   returns 0 with reason="verification-missing" (legacy fallback) so
#   existing changes without verification history are not broken.
#   Set RDDF_REQUIRE_VERIFIER_CONTRACT=yes to enforce strict mode and
#   block on missing verification.
verifier_contract_check() {
  local change_name="${1:-}"
  local project_root="${2:-}"
  [[ -z "$change_name" ]] && return 0

  if [ -z "$project_root" ]; then
    project_root="${RDDF_PROJECT_ROOT:-${PROJECT_ROOT:-$(pwd)}}"
  fi

  local require_strict="${RDDF_REQUIRE_VERIFIER_CONTRACT:-no}"

  export RDDF_PROJECT_ROOT="$project_root"
  local pythonpath="${PROJECT_ROOT:-${REPO_ROOT:-}}"
  if [ -z "$pythonpath" ]; then
    pythonpath="$(git -C "$project_root" rev-parse --show-toplevel 2>/dev/null || echo "$project_root")"
  fi
  local result
  result=$(RDDF_PROJECT_ROOT="$project_root" \
           FEATURE_ARCHIVE_GATE="${FEATURE_ARCHIVE_GATE:-off}" \
           PYTHONPATH="$pythonpath" \
           python3 -m _lib.verifier.archive_gate check "$change_name" 2>/dev/null) || true
  unset RDDF_PROJECT_ROOT

  if [ "$result" = "READY" ]; then
    return 0
  fi

  if [ "$require_strict" != "yes" ] && [[ "$result" == *"verification missing"* ]]; then
    echo "⚠️  verifier contract: $result (legacy fallback, set RDDF_REQUIRE_VERIFIER_CONTRACT=yes to enforce)"
    return 0
  fi

  echo "❌ verifier contract: $result"
  return 1
}

# archive_gate_check <change_name> [tasks_root]
#   Returns 0 if change has at least 1 completed task ([x]), returns 1 if 0.
#   Honors FORCE_ARCHIVE_INCOMPLETE=yes to bypass the gate.
#   tasks_root (optional) is the directory containing openspec/changes/<name>/tasks.md
#   — typically the worktree path in worktree mode or the main repo path in
#   lightweight mode. If omitted, falls back to the current working directory.
#
# ADR-0035 §1: verifier-archive-gate boundary
# This function implements scenario 2 (fallback) when rdd-verifier is
# skipped (SKIP_RDD_VERIFIER=yes). For scenario 1 (standard), rdd-verifier
# already wrote the verdict cache. Scenario 3 (halted) is blocked upstream
# by rdd-verifier max_loops guard. See docs/adr/ADR-0035-verifier-archive-
# gate-boundary.md for full semantics (4 scenarios + STRICT_AC_GATE escalation).
archive_alignment_gate() {
  local tasks_root="${1:-}"
  local change_name="${2:-}"
  [[ -z "$change_name" ]] && return 0
  local pkg_root
  pkg_root="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." 2>/dev/null && pwd)"
  python3 "$pkg_root/_lib/cli/archive_alignment_cmd.py" "$tasks_root" "$change_name"
}

# _audit_bypass <env_var> <reason> <change> <scope> [root]
#   写旁路审计（.rddf/state/.bypass-audit.jsonl）。
#
#   审计落在**被归档的仓**（与其它旁路记录同一处），不是调用者的 cwd ——
#   `rdd doctor --category bypass-audit` 只数 <project root>/.rddf/state/ 下的
#   记录，写到别处的审计等于没人读。
#   reason 为空 ⇒ 记 "no reason given"（旁路仍然可见，不静默）。
_audit_bypass() {
  local env_var="${1:-}" reason="${2:-}" change="${3:-}" scope="${4:-archive-gate}" root="${5:-}"
  [ -z "$env_var" ] && return 0
  [ -z "$reason" ] && reason="no reason given"
  [ -f "$_LIB_DIR/bypass_audit.sh" ] || return 0
  # shellcheck source=/dev/null
  source "$_LIB_DIR/bypass_audit.sh"
  local audit_root
  audit_root=$(cd "$root" 2>/dev/null && main_repo_root 2>/dev/null || echo "")
  [ -z "$audit_root" ] && audit_root="${root:-$PWD}"
  RDDF_PROJECT_ROOT="$audit_root" \
    audit_bypass_log "$env_var" "$reason" "$change" "$scope" || true
}

# archive_debt_gate <tasks_root> <change_name>
#   P3 归档门（ADR-0014 的归档落点）：判**本 change 引入的债务是否已登记**。
#
#   与 P2.5 门（phase2_5_review.sh）分工：P2.5 扫未提交的工作区 diff（找新增
#   标记），P3 扫**已提交**的 delta（base..branch_tip）并判回执是否存在 ——
#   **不要求债务已清理**（清理是人的决定，门只保证债务不无声消失）。
#
#   退出码：0 = 允许（无债务 / 已登记 / 无法界定 delta ⇒ 可见的跳过说明）；
#           1 = 阻断（发现未登记的债务标记）。
archive_debt_gate() {
  local tasks_root="${1:-}" change_name="${2:-}"
  [[ -z "$change_name" ]] && return 0

  local branch_tip=""
  branch_tip=$(git -C "$tasks_root" rev-parse --verify --quiet "openspec/$change_name" 2>/dev/null || echo "")
  if [ -z "$branch_tip" ]; then
    echo "ℹ️  archive_gate: 未找到实现分支 'openspec/$change_name' ⇒ review-debt 债务登记检查未执行"
    return 0
  fi

  local default_branch
  default_branch=$(cd "$tasks_root" 2>/dev/null && find_default_branch 2>/dev/null || true)
  # 默认分支解析成实现分支本身（仓库没有 main/master 等可探测分支时的兜底）
  # ⇒ merge-base 就是分支 tip，delta 恒为空 ⇒ 那不是「没有债务」，是「判不了」。
  if [ "$default_branch" = "openspec/$change_name" ]; then
    echo "ℹ️  archive_gate: 默认分支解析为实现分支 'openspec/$change_name' ⇒ 无法界定提交 delta，review-debt 债务登记检查未执行"
    return 0
  fi
  local base=""
  if [ -n "$default_branch" ]; then
    base=$(git -C "$tasks_root" merge-base "$branch_tip" "$default_branch" 2>/dev/null || echo "")
  fi
  if [ -z "$base" ]; then
    echo "ℹ️  archive_gate: 无法界定 'openspec/$change_name' 相对 '${default_branch:-默认分支}' 的提交 delta ⇒ review-debt 债务登记检查未执行"
    return 0
  fi

  local pkg_root state_root
  pkg_root="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." 2>/dev/null && pwd)"
  state_root=$(cd "$tasks_root" 2>/dev/null && main_repo_root 2>/dev/null || echo "$tasks_root")
  python3 "$pkg_root/_lib/cli/archive_debt_gate_cmd.py" \
    "$state_root" "$tasks_root" "$change_name" "$branch_tip" "$base"
}

# spec_length_gate_run <main_root>
#   归档后 spec 体量门（AC-6）：在 `openspec archive` 成功后跑，复用
#   tests/unit/test_spec_requirement_length.py::_very_long_for 的解析口径。
#   返回码：0 = 通过；1 = 命中（点名 + 指引已打印）；2 = 可见 skip。
spec_length_gate_run() {
  local main_root="${1:-}" pkg_root
  pkg_root="$(cd "$_LIB_DIR/.." 2>/dev/null && pwd)"
  PKG_ROOT="$pkg_root" PROJECT_ROOT="$main_root" python3 - <<'PYEOF' || return $?
import os, sys
sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.spec_length_gate import run_spec_length_gate
raise SystemExit(run_spec_length_gate(os.environ["PROJECT_ROOT"]))
PYEOF
}

# refresh_tasks_snapshot_at_p3 <change_name> [tasks_root]
#   P3 入口的 tasks_done 刷新点（与 P2.5 解耦：P2.5 一旦被跳过，进度真值就断）。
#   - tasks 根必须是 worktree 权威副本：`authoritative_root(project_root, name)`
#   - 必须跑在 `mark_iteration_archived` 之前（writer 对 archived 是 no-op）
#   - fail-open：记账失败不得阻断归档；change 不在 iteration.json ⇒ 打印既有 warning
refresh_tasks_snapshot_at_p3() {
  local change_name="${1:-}" tasks_root="${2:-}"
  [[ -z "$change_name" ]] && return 0
  [ -z "$tasks_root" ] && tasks_root="$PWD"
  local pkg_root project_root
  pkg_root="$(cd "$_LIB_DIR/.." 2>/dev/null && pwd)"
  project_root=$(cd "$tasks_root" 2>/dev/null && main_repo_root 2>/dev/null || echo "$tasks_root")
  PKG_ROOT="$pkg_root" PROJECT_ROOT="$project_root" CHANGE_NAME="$change_name" \
  python3 - <<'PYEOF' || true
import os, sys
pkg = os.environ.get("PKG_ROOT", "")
for r in (pkg, os.environ.get("PROJECT_ROOT", "")):
    if r and r not in sys.path:
        sys.path.insert(0, r)
try:
    from _lib.worktree_paths import authoritative_root
    from skills._lib.iteration.writer import record_tasks_snapshot
    project_root = os.environ["PROJECT_ROOT"]
    name = os.environ["CHANGE_NAME"]
    root = authoritative_root(project_root, name)
    msg = record_tasks_snapshot(project_root, name, phase="execute", tasks_root=root)
    if msg:
        print(f"  ⚠️  {msg}", file=sys.stderr)
except Exception as e:  # noqa: BLE001 - bookkeeping is fail-open
    print(f"  ⚠️  task snapshot refresh failed: {e}", file=sys.stderr)
PYEOF
  return 0
}

archive_gate_check() {
  local change_name="${1:-}"
  local tasks_root="${2:-}"
  [[ -z "$change_name" ]] && return 0

  if [ -z "$tasks_root" ]; then
    tasks_root="."
  fi

  # P3 入口刷新 tasks_done（两条归档路径共用；在 mark_iteration_archived 之前）
  refresh_tasks_snapshot_at_p3 "$change_name" "$tasks_root"

  # D2 (ADR-0068): change-alignment gate runs BEFORE the
  # FORCE_ARCHIVE_INCOMPLETE early return so the new judgement cannot be
  # bypassed silently. Root resolution (worktree-first) happens inside the
  # Python helper via `authoritative_root(tasks_root, change_name)`.
  if [ "${SKIP_CHANGE_ALIGNMENT_GATE:-no}" != "yes" ]; then
    if ! archive_alignment_gate "$tasks_root" "$change_name"; then
      return 1
    fi
  else
    # 旁路不再是静默跳过：必须给理由 + 写 bypass 审计（此前两者都没有 ⇒
    # 对齐门可以被无声关掉，且事后查不到）。
    if [ -z "${RDDF_ALIGNMENT_BYPASS_REASON:-}" ]; then
      echo "❌ archive_gate_check: SKIP_CHANGE_ALIGNMENT_GATE=yes 需要 RDDF_ALIGNMENT_BYPASS_REASON（无理由不放行）"
      return 1
    fi
    _audit_bypass "SKIP_CHANGE_ALIGNMENT_GATE" "$RDDF_ALIGNMENT_BYPASS_REASON" \
      "$change_name" "${RDDF_BYPASS_SCOPE:-archive-gate}" "$tasks_root"
    echo "⏭️  archive_gate_check: change-alignment 门已显式放行（reason: $RDDF_ALIGNMENT_BYPASS_REASON）"
  fi

  # P3 债务登记门（ADR-0014 的归档落点）：判「债务**已登记**」，不判「债务已清理」
  # —— 清理是人的决定，门只保证债务不会无声消失。
  # 放在 FORCE_ARCHIVE_INCOMPLETE 早退**之前**：后者放行的是「任务未完成」，
  # 不是「内容未检查」。
  if [ "${SKIP_REVIEW_DEBT:-no}" = "yes" ]; then
    if [ -z "${SKIP_REVIEW_DEBT_REASON:-}" ]; then
      echo "❌ archive_gate_check: SKIP_REVIEW_DEBT=yes 需要 SKIP_REVIEW_DEBT_REASON（无理由不放行）"
      return 1
    fi
    _audit_bypass "SKIP_REVIEW_DEBT" "$SKIP_REVIEW_DEBT_REASON" \
      "$change_name" "${RDDF_BYPASS_SCOPE:-archive-gate}" "$tasks_root"
    echo "⏭️  archive_gate_check: review-debt 债务登记门已显式放行（reason: $SKIP_REVIEW_DEBT_REASON）"
  else
    if ! archive_debt_gate "$tasks_root" "$change_name"; then
      return 1
    fi
  fi

  if [ "${FORCE_ARCHIVE_INCOMPLETE:-no}" = "yes" ]; then
    # D2 (ADR-0068): the bypass is audited (was a bare `return 0`).
    local _force_audit_root
    _force_audit_root=$(cd "$tasks_root" 2>/dev/null && main_repo_root 2>/dev/null || echo "$tasks_root")
    if [ -f "$_LIB_DIR/bypass_audit.sh" ]; then
      source "$_LIB_DIR/bypass_audit.sh"
      RDDF_PROJECT_ROOT="${_force_audit_root:-$tasks_root}" \
        audit_bypass_log "FORCE_ARCHIVE_INCOMPLETE" "${RDDF_FORCE_ARCHIVE_REASON:-FORCE_ARCHIVE_INCOMPLETE=yes}" "$change_name" "archive-gate" || true
    fi
    return 0
  fi

  # Verifier contract gate (per fix-rdd-verifier-lifecycle-dashboard)
  # Default: legacy fallback (warning only) when verification data absent.
  # Set RDDF_REQUIRE_VERIFIER_CONTRACT=yes to enforce strict blocking.
  if [ "${SKIP_VERIFIER_CONTRACT:-no}" != "yes" ]; then
    if ! verifier_contract_check "$change_name" "$tasks_root"; then
      return 1
    fi
  fi

  local tasks_file="$tasks_root/openspec/changes/$change_name/tasks.md"
  if [ ! -f "$tasks_file" ]; then
    echo "❌ archive_gate_check: tasks.md 缺失 ($tasks_file)。设置 FORCE_ARCHIVE_INCOMPLETE=yes 跳过"
    return 1
  fi

  local completed
  completed=$(grep -c '^- \[x\]' "$tasks_file" 2>/dev/null | head -n1)
  [[ "$completed" =~ ^[0-9]+$ ]] || completed=0

  if [ "$completed" -eq 0 ]; then
    echo "❌ 未实现 (0 个完成任务)。设置 FORCE_ARCHIVE_INCOMPLETE=yes 跳过"
    return 1
  fi

  # Re-archive guard: WARN (or BLOCK if RDDF_REQUIRE_ARCHIVE_UNIQUE=yes) when
  # the change was previously archived. Re-archiving usually signals a stale
  # active dir or partial commit rather than intent.
  local archive_dir="$tasks_root/openspec/changes/archive"
  if [ -d "$archive_dir" ]; then
    local prior_archive
    prior_archive=$(ls -1d "$archive_dir"/*-"$change_name" 2>/dev/null | head -n1 || true)
    if [ -n "$prior_archive" ]; then
      if [ "${RDDF_REQUIRE_ARCHIVE_UNIQUE:-no}" = "yes" ]; then
        echo "❌ archive_gate_check: change '$change_name' already archived at $prior_archive"
        echo "   (RDDF_REQUIRE_ARCHIVE_UNIQUE=yes). Set to no to allow re-archive."
        return 1
      fi
      echo "⚠️  archive_gate_check: '$change_name' already archived at $(basename "$prior_archive")"
      echo "   Re-archiving will create a new dated entry. To block: RDDF_REQUIRE_ARCHIVE_UNIQUE=yes"
    fi
  fi

  # File-presence guard: cross-check the change's improvement `## What Changes`
  # file table against actual disk state. Catches the drift pattern where tasks.md
  # claims files are created/modified but they don't exist on disk.
  # Default: WARN; RDDF_REQUIRE_FILES_PRESENT=yes escalates to BLOCK.
  #
  # ADR-0065 Decision 2（第 4 处按名硬编码）: 派生 change 没有同名 improvement 文件，
  # 原先 `if [ -f ]` 为假 ⇒ 整个 guard 静默跳过（等于没有 guard）。改为先读 builder
  # handoff 里持久化的 improvement_name，再回落 change 名；两者都取不到时**报出来**。
  local improvement_file=""
  local _guard_state_root
  _guard_state_root=$(cd "$tasks_root" 2>/dev/null && main_repo_root 2>/dev/null || echo "$tasks_root")
  local _guard_src_root="$tasks_root"
  if [ ! -f "$tasks_root/.rddf/state/builder/$change_name.json" ] \
     && [ -n "$_guard_state_root" ] && [ -f "$_guard_state_root/.rddf/state/builder/$change_name.json" ]; then
      _guard_src_root="$_guard_state_root"
  fi
  local _guard_improvement
  _guard_improvement=$(BH="$_guard_src_root/.rddf/state/builder/$change_name.json" python3 -c '
import json, os
try:
    with open(os.environ["BH"], encoding="utf-8") as f:
        print((json.load(f) or {}).get("improvement_name") or "")
except Exception:
    print("")
' 2>/dev/null || echo "")
  if [ -n "$_guard_improvement" ] \
     && [ -f "$tasks_root/.rddf/improvements/$_guard_improvement.md" ]; then
    improvement_file="$tasks_root/.rddf/improvements/$_guard_improvement.md"
  elif [ -n "$_guard_improvement" ] && [ -n "$_guard_state_root" ] \
     && [ -f "$_guard_state_root/.rddf/improvements/$_guard_improvement.md" ]; then
    improvement_file="$_guard_state_root/.rddf/improvements/$_guard_improvement.md"
  elif [ -f "$tasks_root/.rddf/improvements/$change_name.md" ]; then
    improvement_file="$tasks_root/.rddf/improvements/$change_name.md"
  fi
  if [ -z "$improvement_file" ] && [ "${SKIP_FILE_PRESENCE_CHECK:-no}" != "yes" ]; then
    echo "⚠️  archive_gate: 未找到 $change_name 的 improvement 源（handoff 未记录 improvement_name，且 .rddf/improvements/$change_name.md 不存在）⇒ file-presence guard 本次未执行"
  fi
  if [ -n "$improvement_file" ] && [ "${SKIP_FILE_PRESENCE_CHECK:-no}" != "yes" ]; then
    local missing_paths=()
    local found_table="no"
    # Extract path from each table row. The regex captures the path between
    # backticks in a `| \`PATH\` | KIND | ...` row where KIND is 新|扩|改.
    while IFS= read -r path; do
      [ -z "$path" ] && continue
      found_table="yes"
      local abs="$tasks_root/$path"
      if [ ! -e "$abs" ]; then
        missing_paths+=("$path")
      fi
    done < <(grep -E '^\| `[^`]+` \| (新|扩|改) \|' "$improvement_file" 2>/dev/null \
             | sed -n "s/^| \`\([^\`]*\)\` | [新|扩|改] |.*/\1/p")
    if [ "$found_table" = "yes" ] && [ "${#missing_paths[@]}" -gt 0 ]; then
      if [ "${RDDF_REQUIRE_FILES_PRESENT:-no}" = "yes" ]; then
        echo "❌ archive_gate_check: $change_name declares ${#missing_paths[@]} path(s) but missing on disk:"
        printf '   - %s\n' "${missing_paths[@]}"
        echo "   (RDDF_REQUIRE_FILES_PRESENT=yes). To skip: SKIP_FILE_PRESENCE_CHECK=yes"
        return 1
      fi
      echo "⚠️  archive_gate_check: $change_name declares ${#missing_paths[@]} path(s) but missing on disk:"
      printf '   - %s\n' "${missing_paths[@]}"
      echo "   To block: RDDF_REQUIRE_FILES_PRESENT=yes | To skip: SKIP_FILE_PRESENCE_CHECK=yes"
    fi
  fi

  # AC verification step — SHA-bound verdict cache only (ADR-0045).
  # v2.0: the ac-verifier subprocess fallback is removed; the canonical
  # cache is written by rdd-verifier (agent LLM protocol per
  # skills/rdd-verifier/SKILL.md). Missing/stale cache fails closed unless
  # the audited bypass (SKIP_RDD_VERIFIER=yes + RDDF_VERIFIER_BYPASS_REASON)
  # is set. SKIP_AC_VERIFICATION=yes skips this gate entirely (exit 0).
  if [ "${SKIP_AC_VERIFICATION:-no}" != "yes" ]; then
    local proposal_file="$tasks_root/openspec/changes/$change_name/proposal.md"
    if [ -f "$proposal_file" ]; then
      # --- Cache roots (fix-verifier-gate-cache-root) -------------------------
      # Two roots, each with one job:
      #   gate root  ($tasks_root) — the change's artifacts + the CONTRACT root
      #                            for the verdict cache
      #   state root (canonical)   — the project registry + the batch CLI's
      #                            cache (rddf rdd-verify writes there)
      # The gate root wins; the state root is the fallback. When BOTH hold a
      # cache the gate root is used and the other side is reported (never
      # merged, never silently preferred).
      local state_root=""
      state_root=$(cd "$tasks_root" 2>/dev/null && main_repo_root || true)
      local cache_root="$tasks_root"
      local verdict_cache_file="$cache_root/.rddf/state/verifier/.ac-verdict-${change_name}.json"
      if [ -n "$state_root" ] && [ "$state_root" != "$cache_root" ]; then
        local state_cache_file="$state_root/.rddf/state/verifier/.ac-verdict-${change_name}.json"
        if [ -f "$verdict_cache_file" ] && [ -f "$state_cache_file" ]; then
          echo "ℹ️  archive_gate_check: a verdict cache also exists in $state_root; using the gate root $cache_root (CONTRACT)"
        elif [ ! -f "$verdict_cache_file" ] && [ -f "$state_cache_file" ]; then
          cache_root="$state_root"
          verdict_cache_file="$state_cache_file"
          echo "ℹ️  archive_gate_check: verdict cache found in $cache_root (not the gate root $tasks_root)"
        fi
      fi

      # --- Freshness anchor (fix-verifier-gate-cache-root) -------------------
      # The anchor is the IMPLEMENTATION BRANCH TIP, not HEAD:
      #   * it is what the write side records
      #     (_lib/verifier/branch.py::resolve_implementation_commit), so the
      #     reader and the writer agree;
      #   * it is root-independent (the ref lives in the shared repository),
      #     so the cache stays fresh whichever root it is read from;
      #   * HEAD was WRONG in the openspec_tracked=false path, where the main
      #     repo has just been switched to the default branch — a perfectly
      #     good cache was reported as stale.
      local current_sha=""
      current_sha=$(git -C "$tasks_root" rev-parse --verify --quiet "openspec/$change_name" 2>/dev/null || echo "")
      if [ -z "$current_sha" ] && [ -n "$state_root" ] && [ "$state_root" != "$tasks_root" ]; then
        # The ref lives in the shared repository: both roots answer the same.
        current_sha=$(git -C "$state_root" rev-parse --verify --quiet "openspec/$change_name" 2>/dev/null || echo "")
      fi
      [ -n "$current_sha" ] || current_sha="unknown"
      if [ "$current_sha" = "unknown" ]; then
        echo "⚠️  archive_gate_check: cannot resolve the implementation branch 'openspec/$change_name' from $tasks_root"
      fi

      local cache_sha="" cache_has_fail="no"
      if [ -f "$verdict_cache_file" ]; then
        local cache_info
        cache_info=$(VERDICT_CACHE_FILE="$verdict_cache_file" python3 -c '
import json, os, sys
try:
    d = json.load(open(os.environ["VERDICT_CACHE_FILE"]))
except Exception:
    print("|no")
    sys.exit(0)
sha = d.get("codebase_commit", "")
has_fail = any(v.get("status") == "fail" for v in (d.get("verdict") or []))
print(sha + "|no" if not has_fail else sha + "|yes")
' 2>/dev/null || echo "|no")
        cache_sha="${cache_info%%|*}"
        cache_has_fail="${cache_info##*|}"

        if [ -n "$cache_sha" ] && [ "$cache_sha" = "$current_sha" ]; then
          echo "♻️  Reusing verifier verdict cache (commit $cache_sha)"
          # verifier-v2-hardening (oracle risk #1): fail closed on incomplete
          # verdict (length mismatch / unknown ac_id / duplicate). Calls the
          # Python helper via subprocess with env-var passing (Oracle C1).
          local integrity_result pkg_root
          # Resolve the PACKAGE root (the directory that contains `_lib/`) from
          # this script's location — works in test fixtures where tasks_root is
          # an unrelated tmp dir. NOT the repository root: the two used to be
          # called `main_root` each, which is how the two got confused.
          local script_dir
          script_dir="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
          pkg_root="$(cd "$script_dir/.." && pwd)"
          # The two roots are passed EXPLICITLY (fix-verifier-gate-cache-root):
          # the proposal comes from the gate root, the cache from the root it
          # was actually found in. One env var used to carry both.
          integrity_result=$(RDDF_PROJECT_ROOT="$tasks_root" \
            CHANGE_NAME_FOR_INTEGRITY="$change_name" \
            python3 "$pkg_root/_lib/cli/rdd_verify_cmd.py" --validate-cache-for-archive \
              --proposal-root "$tasks_root" --cache-root "$cache_root" 2>/dev/null || true)
          if [ -z "$integrity_result" ]; then
            integrity_result='{"complete":false,"problems":["helper invocation failed"]}'
          fi
          local incomplete
          incomplete=$(printf '%s' "$integrity_result" | python3 -c '
import json, sys
try:
    d = json.loads(sys.stdin.read())
except Exception:
    print("yes"); sys.exit(0)
print("no" if d.get("complete") else "yes")
')
          if [ "$incomplete" = "yes" ]; then
            echo "❌ archive_gate_check: cached verdict is incomplete; refusing to archive"
            printf '%s' "$integrity_result" | python3 -c '
import json, sys
try:
    d = json.loads(sys.stdin.read())
    for p in d.get("problems", []):
        print("  - " + str(p))
except Exception:
    pass
' 2>/dev/null
            return 1
          fi
          # D7 (ADR-0068): an explicit 0-AC exemption must leave an audit row.
          local ac_exemption_reason
          ac_exemption_reason=$(printf '%s' "$integrity_result" | python3 -c '
import json, sys
try:
    d = json.loads(sys.stdin.read())
except Exception:
    print(""); sys.exit(0)
print(d.get("ac_exemption_reason") or "")
')
          if [ -n "$ac_exemption_reason" ]; then
            echo "⏭️  archive_gate_check: 0-AC explicit exemption accepted (reason: $ac_exemption_reason)"
            if [ -f "$_LIB_DIR/bypass_audit.sh" ]; then
              source "$_LIB_DIR/bypass_audit.sh"
              RDDF_PROJECT_ROOT="${state_root:-$tasks_root}" \
                audit_bypass_log "AC_SOURCE_NONE" "$ac_exemption_reason" "$change_name" "archive-gate" || true
            fi
          fi
          if [ "$cache_has_fail" = "yes" ]; then
            if [ "${STRICT_AC_GATE:-no}" = "yes" ]; then
              echo "❌ archive_gate_check: AC verification failed under STRICT_AC_GATE (cached)"
              VERDICT_CACHE_FILE="$verdict_cache_file" python3 -c '
import json, os
try:
    d = json.load(open(os.environ["VERDICT_CACHE_FILE"]))
    for v in d.get("verdict", []):
        if v.get("status") == "fail":
            print("  " + str(v.get("ac_id", "?")) + ": " + str(v.get("reasoning", "no reasoning")))
except Exception:
    pass
' 2>/dev/null
              return 1
            fi
            echo "⚠️  archive_gate_check: cached verdict has failed ACs (set STRICT_AC_GATE=yes to block)"
          fi
        else
          echo "⚠️  verifier verdict cache stale (cached: ${cache_sha:-none}, current: $current_sha)"
          cache_sha=""
        fi
      fi

      if [ -z "$cache_sha" ]; then
        # No fresh cache → no ac-verifier fallback (ADR-0045). Fail closed
        # unless the audited bypass path is taken.
        if [ "${SKIP_RDD_VERIFIER:-no}" = "yes" ]; then
          if [ -n "${RDDF_VERIFIER_BYPASS_REASON:-}" ]; then
            echo "⏭️  archive_gate_check: verification bypassed (SKIP_RDD_VERIFIER=yes; reason: $RDDF_VERIFIER_BYPASS_REASON)"
            if [ -f "$_LIB_DIR/bypass_audit.sh" ]; then
              source "$_LIB_DIR/bypass_audit.sh"
              # The audit lands in the project being archived — its canonical
              # root — not in whatever cwd the caller had. `rdd doctor
              # --category bypass-audit` only counts
              # <project root>/.rddf/state/.bypass-audit.jsonl, so an entry
              # written to cwd is an audit nobody ever reads. `$state_root` is
              # resolved above (the main repo); the gate root is the fallback
              # when the main repo cannot be resolved. The sibling bypass
              # (ARCHIVE_ALLOW_UNMERGED, above) pins `$main_root` for exactly
              # the same reason — the two must not disagree.
              RDDF_PROJECT_ROOT="${state_root:-$tasks_root}" \
                audit_bypass_log "SKIP_RDD_VERIFIER" "$RDDF_VERIFIER_BYPASS_REASON" "$change_name" "verifier" || true
            fi
          else
            echo "❌ archive_gate_check: SKIP_RDD_VERIFIER=yes requires RDDF_VERIFIER_BYPASS_REASON (fail closed)"
            return 1
          fi
        else
          echo "❌ archive_gate_check: no valid verdict cache for '$change_name' (current commit $current_sha)"
          echo "   Run 'rddf rdd-verify $change_name' first — the AI agent verifies ACs per"
          echo "   skills/rdd-verifier/SKILL.md § LLM Verification Protocol (v2.0 新增 — 核心) and"
          echo "   writes .rddf/state/verifier/.ac-verdict-${change_name}.json."
          echo "   Or set SKIP_RDD_VERIFIER=yes + RDDF_VERIFIER_BYPASS_REASON to bypass."
          return 1
        fi
      fi
    fi
  else
    # AC 门旁路不再是静默跳过：必须给理由 + 写 bypass 审计（此前两者都没有
    # ⇒ AC 门可以被无声关掉，且事后查不到）。
    if [ -z "${RDDF_AC_VERIFY_BYPASS_REASON:-}" ]; then
      echo "❌ archive_gate_check: SKIP_AC_VERIFICATION=yes 需要 RDDF_AC_VERIFY_BYPASS_REASON（无理由不放行）"
      return 1
    fi
    _audit_bypass "SKIP_AC_VERIFICATION" "$RDDF_AC_VERIFY_BYPASS_REASON" \
      "$change_name" "${RDDF_BYPASS_SCOPE:-archive-gate}" "$tasks_root"
    echo "⏭️  archive_gate_check: AC 验证门已显式放行（reason: $RDDF_AC_VERIFY_BYPASS_REASON）"
  fi
  return 0
}

# archive_change <name>
#   Full archive flow used by status.md Mode C and guide-ship.md Phase 3.
#   Steps:
#     1. Resolve worktree path, default branch, and main repo root
#     2. Pre-merge commit check (check_worktree_commits)
#     3. Switch to main repo, checkout default branch
#        (switch_to_default_branch)
#     4. Merge worktree branch, --ff-only or --no-ff
#        (merge_feature_branch)
#     5. Post-merge verification (verify_merge_result)
#     6. openspec archive <name> --yes (kept inline - CLI, not lib)
#     7. git worktree remove + git branch -d (or -D via FORCE_BRANCH_DELETE)
#        (cleanup_worktree_and_branch)
#   Returns 0 on success, 1 on any failure.
#
#   Environment:
#     FORCE_BRANCH_DELETE=yes  - fall back to `git branch -D` if `-d`
#                                fails (worktree branch not fully merged)
# --- worktree artifacts: 基线记录 + 归档前同步 + delta 预检（面 B/C）----------
#
# 权威副本 = **worktree**（被实现、被验证的那一份）；基线 = P2 carry 时刻的 per-file sha256
# （记进 builder handoff 的 `artifact_baseline`）。
# 四格真值表（design D-3）：
#   主仓==基线 & worktree==基线 ⇒ 无操作
#   主仓==基线 & worktree≠基线 ⇒ 覆盖主仓（worktree 赢）
#   主仓≠基线 & worktree==基线 ⇒ fail-closed（主仓被第三方改过）
#   主仓≠基线 & worktree≠基线 ⇒ fail-closed（两侧都动过）
# 冲突一律 **拒绝并指名到文件**（不静默择一）。

# record_artifact_baseline <state_root> <change_name> <exec_dir>
# 把 exec_dir（worktree）里那两个相对路径下的**每个文件**的 sha256 记进 builder handoff
# （handoff 落在 canonical state 根 = 主仓；文件内容取自 worktree）。
record_artifact_baseline() {
  local state_root="${1:-}" change_name="${2:-}" exec_dir="${3:-}"
  [ -n "$state_root" ] && [ -n "$change_name" ] && [ -n "$exec_dir" ] || return 1
  STATE_ROOT="$state_root" CHANGE_NAME="$change_name" EXEC_DIR="$exec_dir" python3 - <<'PY'
import hashlib, json, os, pathlib, sys

state_root = pathlib.Path(os.environ["STATE_ROOT"])
exec_dir = pathlib.Path(os.environ["EXEC_DIR"])
change = os.environ["CHANGE_NAME"]
rels = [f"openspec/changes/{change}", f".rddf/plans/{change}.md"]
baseline = {}
for rel in rels:
    base = exec_dir / rel
    files = []
    if base.is_dir():
        files = [p for p in sorted(base.rglob("*")) if p.is_file()]
    elif base.is_file():
        files = [base]
    for p in files:
        baseline[str(p.relative_to(exec_dir))] = hashlib.sha256(p.read_bytes()).hexdigest()
if not baseline:
    print("ℹ️  无 change artifacts 可记录基线", file=sys.stderr)
    sys.exit(0)
sys.path.insert(0, str(state_root))
handoff_path = state_root / ".rddf" / "state" / "builder" / f"{change}.json"
try:
    existing = json.loads(handoff_path.read_text(encoding="utf-8"))
except (OSError, ValueError):
    existing = {}
if existing.get("artifact_baseline"):
    # 幂等：已有基线 ⇒ **不重记**（P2 重跑不得把基线刷成最近一次 carry 后的状态 ⇒
    # 漂移检测能力会静默消失）。
    print(f"ℹ️  基线已存在（{len(existing['artifact_baseline'])} 个文件）⇒ 不重记", file=sys.stderr)
    sys.exit(0)
try:
    from _lib.builder_handoff import update_builder_handoff
except ImportError:  # pragma: no cover - 源码布局缺失时降级为直接写 JSON
    path = state_root / ".rddf" / "state" / "builder" / f"{change}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    doc["artifact_baseline"] = baseline
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"artifact baseline recorded: {len(baseline)} file(s)")
    sys.exit(0)
update_builder_handoff(str(state_root), change, artifact_baseline=baseline)
print(f"artifact baseline recorded: {len(baseline)} file(s)")
PY
}

# sync_worktree_artifacts <main_root> <wt_path> <change_name>
# 把 worktree 的 change artifacts 同步回主仓（权威副本 = worktree）。
sync_worktree_artifacts() {
  local main_root="${1:-}" wt_path="${2:-}" change_name="${3:-}"
  [ -n "$main_root" ] && [ -n "$wt_path" ] && [ -n "$change_name" ] || {
    echo "❌ sync_worktree_artifacts: 参数不足" >&2; return 1; }
  [ "$main_root" != "$wt_path" ] || return 0
  MAIN_ROOT="$main_root" WT_PATH="$wt_path" CHANGE_NAME="$change_name" python3 - <<'PY'
import hashlib, json, os, pathlib, shutil, sys

main_root = pathlib.Path(os.environ["MAIN_ROOT"])
wt_path = pathlib.Path(os.environ["WT_PATH"])
change = os.environ["CHANGE_NAME"]
rels = [f"openspec/changes/{change}", f".rddf/plans/{change}.md"]


def sha(p: pathlib.Path) -> str:
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()
    except OSError:
        return ""


def files_under(base: pathlib.Path, root: pathlib.Path) -> dict:
    """base 下的每个文件 ⇒ {**相对 root** 的路径: 路径}（两侧必须用同一相对形状）。"""
    out = {}
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            if p.is_file():
                out[str(p.relative_to(root))] = p
    elif base.is_file():
        out[str(base.relative_to(root))] = base
    return out


baseline = {}
handoff = main_root / ".rddf" / "state" / "builder" / f"{change}.json"
try:
    baseline = json.loads(handoff.read_text(encoding="utf-8")).get("artifact_baseline") or {}
except (OSError, ValueError):
    baseline = {}

main_files, wt_files = {}, {}
for rel in rels:
    main_files.update(files_under(main_root / rel, main_root))
    wt_files.update(files_under(wt_path / rel, wt_path))

if not baseline:
    # 没有基线 ⇒ 无法区分「谁被改过」⇒ **放弃冲突检测**，但仍按权威副本规则
    # （D-1：worktree 是被实现、被验证的那一份）**覆盖**主仓副本 ⇒ 面 B 不静默失效。
    # ⚠️ 只覆盖、不删除（worktree 侧整体缺失可能是「有人在 worktree 里先跑了 openspec archive」）。
    print(
        f"⚠️  无 artifact 基线（{change}）⇒ 无法做冲突检测 ⇒ 按「worktree 是权威副本」覆盖主仓（只覆盖，不删除）",
        file=sys.stderr,
    )
    for rel_path in sorted(wt_files):
        dst = main_root / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(wt_files[rel_path], dst)
        print(f"♻️  同步（无基线 · worktree → 主仓）：{rel_path}")
    sys.exit(0)

# worktree 侧的 change 目录整体缺失/为空 ⇒ 可能是「有人在 worktree 里先跑了一次 openspec archive」
# ⇒ 此时基线里的每个文件都会算成「worktree 主动删除」⇒ 批量删主仓的 artifacts（openspec/ 未入库 ⇒ 不可恢复）。
# ⇒ 这种情况一律 fail-closed。
wt_change_dir = wt_path / "openspec" / "changes" / change
if baseline and not (wt_change_dir.is_dir() and any(wt_change_dir.rglob("*"))):
    print(
        f"❌ 归档中止：worktree 侧的 change 目录缺失或为空（{wt_change_dir}）"
        "⇒ 无法区分「主动删除」与「目录已被移走」⇒ 不做批量删除，请人工确认",
        file=sys.stderr,
    )
    sys.exit(1)

conflicts, to_copy, to_delete = [], [], []
for rel_path in sorted(set(main_files) | set(wt_files) | set(baseline)):
    b = baseline.get(rel_path, "")
    m = sha(main_files[rel_path]) if rel_path in main_files else ""
    w = sha(wt_files[rel_path]) if rel_path in wt_files else ""
    main_changed = (m != b) if b else bool(m)
    wt_changed = (w != b) if b else bool(w)
    # 两侧逐字节相同（含两侧同缺）⇒ **无真实分歧** ⇒ no-op 放行。
    # 原判定只看「每一侧各自是否偏离 baseline」，从不比较两侧彼此是否相同
    # ⇒ 主仓照归档提示 merge 过（内容与 worktree 逐字节相同）后「两侧都偏离 baseline」恒成立
    # ⇒ 被误判成冲突并中止归档（流程给出的解锁步骤自己触发了拒绝）。
    # ⚠ 不放宽真分歧：m != w 时仍走下面的四格判定（真冲突仍 exit 1 并点名文件）。
    if m == w:
        continue
    if wt_changed and main_changed:
        conflicts.append((rel_path, b, m, w))
    elif wt_changed and not main_changed:
        (to_copy if rel_path in wt_files else to_delete).append(rel_path)
    elif main_changed and not wt_changed:
        conflicts.append((rel_path, b, m, w))

if conflicts:
    print("❌ 归档中止：主仓与 worktree 的 change artifacts 冲突（不静默择一）", file=sys.stderr)
    for rel_path, b, m, w in conflicts:
        print(f"   - {rel_path}  baseline={b[:12]} main={m[:12]} worktree={w[:12]}", file=sys.stderr)
    print("   请人工决定保留哪一侧（解决后重跑归档）", file=sys.stderr)
    sys.exit(1)

for rel_path in to_copy:
    dst = main_root / rel_path
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(wt_files[rel_path], dst)
    print(f"♻️  同步（worktree → 主仓）：{rel_path}")
for rel_path in to_delete:
    dst = main_root / rel_path
    if dst.exists():
        dst.unlink()
        print(f"🗑️  同步（删除语义：worktree 侧已删）：{rel_path}")
PY
}

# archive_delta_target_check <main_root> <change_name>
# MODIFIED / RENAMED 的 delta 目标 capability 必须**已经存在** —— 否则 openspec
# archive 会以 "target spec does not exist; only ADDED requirements are allowed
# for new specs" 中止（delta 已被 merge 进主 spec，改不回来了）。
#
# 目标解析与 openspec 完全一致（delta 在 `specs/` 下的相对路径 = 目标 capability
# 路径）⇒ 守卫判的就是 openspec 真会写的那一个文件。实现复用
# `_lib/validate_delta_targets.py`（单一真源；P0 生成侧与 P3 归档侧共用）。
#
# ⚠ 与 archive_spec_preflight 的分工：preflight 守「delta 形态」（场景名重名 /
#   ADDED 同名 requirement）与「备份目标 spec」；本守卫守「目标 capability 存不存在」。
#   两者都必须跑在 `openspec archive` 之前（archive 之后就无法 revert）。
archive_delta_target_check() {
  local main_root="${1:-}" change_name="${2:-}"
  [ -n "$main_root" ] && [ -n "$change_name" ] || {
    echo "❌ archive_delta_target_check: 参数不足" >&2; return 1; }
  # Idempotency: a re-run after the change was archived finds no change dir
  # (openspec archive MOVES it into openspec/changes/archive/) ⇒ there is no
  # delta left to guard ⇒ pass. The CLI below is strict on purpose (a NAMED
  # change that does not exist is an error for its own callers, e.g. CI).
  if [ ! -d "$main_root/openspec/changes/$change_name" ]; then
    return 0
  fi
  local validator="$_LIB_DIR/validate_delta_targets.py"
  if [ ! -f "$validator" ]; then
    echo "❌ archive_delta_target_check: 找不到 $validator（无法校验 delta 目标）" >&2
    return 1
  fi
  if ! python3 "$validator" "$change_name" --root "$main_root" 2>/dev/null; then
    echo "❌ 归档中止：delta 目标 capability 不存在（openspec archive 会以 'target spec does not exist' 中止）" >&2
    python3 "$validator" "$change_name" --root "$main_root" || true
    return 1
  fi
  return 0
}

# archive_spec_preflight <main_root> <change_name>
# 1) delta 内每个 requirement 的**场景名唯一性**（同名替代是合法形态；重复才是静默矛盾）；
# 2) 应用 delta 前把目标 spec 备份到 .rddf/state/spec-backup/（openspec/ 未入库 ⇒ 无 revert 兜底）。
archive_spec_preflight() {
  local main_root="${1:-}" change_name="${2:-}"
  [ -n "$main_root" ] && [ -n "$change_name" ] || {
    echo "❌ archive_spec_preflight: 参数不足" >&2; return 1; }
  MAIN_ROOT="$main_root" CHANGE_NAME="$change_name" python3 - <<'PY'
import os, pathlib, re, shutil, sys

main_root = pathlib.Path(os.environ["MAIN_ROOT"])
change = os.environ["CHANGE_NAME"]
delta_root = main_root / "openspec" / "changes" / change / "specs"
backup_root = main_root / ".rddf" / "state" / "spec-backup" / change
problems = []
for delta in sorted(delta_root.glob("*/spec.md")):
    text = delta.read_text(encoding="utf-8")
    for m in re.finditer(
        r"^### Requirement: (.+?)\s*$(.*?)(?=^### Requirement:|^## (?:ADDED|MODIFIED|REMOVED|RENAMED) Requirements|\Z)",
        text,
        re.M | re.S,
    ):
        req, block = m.group(1), m.group(2)
        names = re.findall(r"^#### Scenario: (.+)$", block, re.M)
        for name in sorted({n for n in names if names.count(n) > 1}):
            problems.append(
                f"{delta.relative_to(main_root)} :: requirement '{req}' 内场景名重复: {name}"
            )
    cap = delta.parent.name
    target = main_root / "openspec" / "specs" / cap / "spec.md"
    # S4：ADDED 形态下，若 requirement 名已存在于目标 capability ⇒ 应用后可能出现两个同名
    # requirement（场景名不重复 ⇒ 唯一性守卫查不出）⇒ 同样拒绝并指名。
    if target.is_file():
        main_text = target.read_text(encoding="utf-8")
        added_section = re.search(
            r"^## ADDED Requirements\s*$(.*?)(?=^## |\Z)", text, re.M | re.S
        )
        if added_section:
            for req in re.findall(r"^### Requirement: (.+?)\s*$", added_section.group(1), re.M):
                if re.search(rf"^### Requirement: {re.escape(req)}\s*$", main_text, re.M):
                    problems.append(
                        f"{delta.relative_to(main_root)} :: ADDED requirement '{req}' "
                        "在目标 capability 的主 spec 里已存在 ⇒ 该形态的结果不确定"
                        "（openspec 按 requirement 名键控：是替代还是重复无法从 delta 看出）"
                    )
    if target.is_file():
        dst = backup_root / cap / "spec.md"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, dst)
        print(
            f"💾 备份目标 spec：openspec/specs/{cap}/spec.md → "
            f".rddf/state/spec-backup/{change}/{cap}/spec.md"
        )
if problems:
    print(
        "❌ 归档中止：delta 形态不安全（原因见下：delta 内重名场景 / ADDED 同名 requirement 已存在）。"
        "前者归档后会留下两条同名且 THEN 矛盾的静默矛盾，而 openspec validate 不报。",
        file=sys.stderr,
    )
    for p in problems:
        print("   - " + p, file=sys.stderr)
    sys.exit(1)
print("✅ delta 场景唯一性检查通过")
PY
}

archive_change() {
  local name="${1:-}" wt_path branch default_branch main_root
  [[ -z "$name" ]] && { echo "❌ 需要 change 名称"; return 1; }

  wt_path=$(wt_path_for_branch "$name" 2>/dev/null || true)
  branch="openspec/$name"
  default_branch=$(find_default_branch)
  main_root=$(main_repo_root)

  if [ -z "$wt_path" ]; then
    echo "❌ 找不到 worktree for $branch"
    return 1
  fi
  if [ -z "$main_root" ] || [ ! -d "$main_root" ]; then
    echo "❌ 无法确定项目根目录（不在 git 仓库内？）"
    return 1
  fi

  local openspec_tracked="true"
  if [ -f "$main_root/.rddf/project.yaml" ] && [ -f "$_LIB_DIR/project_config.sh" ]; then
    # shellcheck disable=SC1090
    source "$_LIB_DIR/project_config.sh"
    openspec_tracked=$(PROJECT_ROOT="$main_root" project_yaml_get "git.openspec_tracked" "true")
  fi

  if [ "$openspec_tracked" = "false" ] || [ "$openspec_tracked" = "False" ]; then
    echo "📦 openspec_tracked=false: 跳过 git merge/commit"
    switch_to_default_branch "$main_root" "$default_branch" || return 1
    # Trunk gate (ADR-0061): the archive does NOT merge for you, but it MUST
    # not claim success while the implementation is still stranded on the
    # branch. Runs BEFORE the AC gate: it is cheap, deterministic, and its
    # guidance ("merge this branch") is the actionable one.
    # Consume the three states SEPARATELY (ADR-0061 V-14):
    #   0 → allow, 1 → refuse, 2 → allow + warning (the function printed it).
    # `if ! cmd` would fold state 2 into a refusal.
    _premerge_rc=0
    archive_premerge_check "$main_root" "$branch" "$default_branch" "$wt_path" || _premerge_rc=$?
    if [ "$_premerge_rc" -eq 1 ]; then
      return 1
    fi
    # Archive gate (ADR-0035) must run on this branch too: the tracked branch
    # only reaches it at step 2.5, which sits below this early return.
    # tasks_root = $main_root (not $wt_path): this branch exists precisely
    # because openspec/ is untracked, so a fresh worktree carries neither
    # openspec/changes/<name>/tasks.md nor the gitignored .rddf/state/verifier/.
    # Output is NOT silenced — a rejected archive must say why and how to unblock.
    # 面 B/C（design D-2）：**先同步** worktree 的 change artifacts 回主仓（权威副本 = worktree），
    # 再让门读主仓副本 —— 门随后读到的 tasks.md 已是最新 ⇒ worktree 内勾完 tasks 不再被拒。
    # delta 守卫 + 目标 spec 备份也必须在 `openspec archive` 之前（之后无法 revert）。
    if [ -n "$wt_path" ] && [ "$wt_path" != "$main_root" ] && [ -d "$wt_path" ]; then
        sync_worktree_artifacts "$main_root" "$wt_path" "$name" || return 1
    fi
    archive_delta_target_check "$main_root" "$name" || return 1
    archive_spec_preflight "$main_root" "$name" || return 1
    archive_gate_check "$name" "$main_root" || return 3
    if ! openspec archive "$name" --yes; then
      echo "❌ openspec archive 失败"
      return 1
    fi
    # 归档后 spec 体量门（AC-6）：归档已发生 ⇒ 不得回滚（余下步骤照跑，末尾按 rc 判返回码）
    local _spec_len_rc=0
    spec_length_gate_run "$main_root" || _spec_len_rc=$?
    # 6.5 Close linked GitHub issues (ADR-0027 §6.1 双模式覆盖；与 tracked 分支 :1589 同一函数）。
    # openspec_tracked=false 分支此前漏了这一跳 ⇒ 归档后 issue 永不关闭（i16 补漏）。
    close_issues_for_change_hook "$name" "$main_root" || true
    # NOTE: Per complete-project-yaml-config-gaps spec
    # §archive-openspec-tracked-skip-git L254, the false branch SHALL NOT
    # call commit_archive_moves. Defense-in-depth: commit_archive_moves
    # itself also short-circuits when openspec_tracked=false (see L795+).
    cleanup_worktree_and_branch "$name" "$main_root" "$wt_path" "$branch" || true
    mark_iteration_archived "$name" "$main_root" ""
    prune_planner_handoff_change "$name" "$main_root"
    # Post-archive cleanup must run on THIS branch too. Until now it only ran
    # at step 9 of the tracked path, so in a tracked=false project (this repo)
    # it never ran at all: `.rddf/plans/<name>.md` survived its own archive —
    # the exact residue `post_archive_cleanup` was extended to remove.
    # No commit here (this branch is expressly git-commit-free): the `git rm`
    # shows up as a staged deletion for the next commit.
    post_archive_cleanup "$main_root" "$name" || true
    if [ "${_spec_len_rc:-0}" -eq 1 ]; then
      echo "❌ spec 体量门报红（归档已完成，更新冻结清单后重跑测试）" >&2
      return 9
    fi
    return 0
  fi

  # 2. Pre-merge commit check (T20)
  check_worktree_commits "$name" >/dev/null || return 1

  # 2.5. Shared completion gate (also called by ship_archive.sh lightweight path).
  # Pass wt_path so the gate reads the up-to-date tasks.md from the worktree,
  # not the stale copy on the default branch.
  # Output is NOT silenced (like the openspec_tracked=false branch): a
  # refused archive must say why and how to unblock — the caller
  # (phase3 / rddf archive) surfaces it to the user.
  archive_gate_check "$name" "$wt_path" || return 3

  # 3. Switch to default branch in main repo
  switch_to_default_branch "$main_root" "$default_branch" || return 1

  # Capture HEAD before/after merge for post-merge verification
  local before_merge after_merge
  before_merge=$(git rev-parse HEAD)
  merge_feature_branch "$main_root" "$branch" "$default_branch" "$name" || return 1
  after_merge=$(git rev-parse HEAD)

  # 5-6. Verify merge + openspec archive (CLI call kept inline)
  # delta 守卫 + 目标 spec 备份：与 tracked=false 分支同一入口（失败形态与路径无关）⇒
  # 必须在每条 `openspec archive` 之前跑（design D-5）。
  archive_delta_target_check "$main_root" "$name" || return 1
  archive_spec_preflight "$main_root" "$name" || return 1
  verify_merge_result "$before_merge" "$after_merge" "$name" || return 1
  if ! openspec archive "$name" --yes; then
    echo "❌ openspec archive 失败"
    return 1
  fi
  # 归档后 spec 体量门（AC-6）：归档已发生 ⇒ 不得回滚（余下步骤照跑，末尾按 rc 判返回码）
  local _spec_len_rc=0
  spec_length_gate_run "$main_root" || _spec_len_rc=$?

  # 6.5 Close linked GitHub issues (ADR-0027 change-b). Failure-tolerant.
  close_issues_for_change_hook "$name" "$main_root" || true

  # 7. Cleanup worktree + branch
  # ADR-0061: the archive already succeeded — a failed cleanup (branch not
  # merged / worktree residue) is reported but MUST NOT turn that into a
  # failure, otherwise the message "archive failed" contradicts the archived
  # record.
  cleanup_worktree_and_branch "$name" "$main_root" "$wt_path" "$branch" || \
    echo "⚠️  归档已完成，但 worktree/分支清理未完全成功（见上）"

  # 7.5 Auto-commit archive file moves (added by add-archive-auto-commit).
  # Tolerate failure (file moves remain in working tree for human review).
  # ⚠ 捕获 stdout 以取回 `ARCHIVE_COMMIT_SHA=` 标记（step 9 的 amend 守卫要判
  #   「HEAD 是不是本次归档提交」）。命令替换的 stdout 回到本 shell ⇒ 变量可见；
  #   helper 的用户可见输出必须回显，否则被吞。
  local _cam_out ARCHIVE_COMMIT_SHA=""
  _cam_out="$(commit_archive_moves "$name" "$main_root")" || true
  printf '%s\n' "$_cam_out" | grep -v '^ARCHIVE_COMMIT_SHA=' || true
  ARCHIVE_COMMIT_SHA="$(printf '%s\n' "$_cam_out" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"

  # 8. Update iteration.json (current sprint tracker). Best-effort.
  local archive_commit_sha=""
  archive_commit_sha=$(git -C "$main_root" rev-parse HEAD 2>/dev/null || echo "")
  mark_iteration_archived "$name" "$main_root" "$archive_commit_sha"
  prune_planner_handoff_change "$name" "$main_root"

  # 8.7 Tasks completion gate (enforce-tasks-completion-before-archive):
  # warn when tasks.md is < 100% complete; STRICT_TASKS_GATE=yes blocks;
  # SKIP_TASKS_GATE=yes bypasses. Default = warning only.
  check_tasks_completion "$name" "$main_root" || true

  # 8.6 Collect L2 violation count (collect-l2-violation-count-on-archive)
  collect_l2_count_wrapper "$name" "$main_root"

  # 8.5 Tasks.md sidecar (fix-tasks-md-archive-residue): snapshot the
  # original tasks.md to .archived-snapshot and replace tasks.md with
  # an archived-skeleton header. Must run AFTER step 8 (mark_iteration_archived)
  # so the [x] count is taken from the original file. Idempotent: skips
  # if sidecar already exists.
  PYTHONPATH="$_LIB_DIR/../.." "$_LIB_DIR/../_lib_iteration_sidecar.py" \
      "$main_root" "$name" \
      2>/dev/null || true
  python3 -c "
import os, sys
sys.path.insert(0, '$main_root')
from skills._lib.iteration.archive_sidecar import write_tasks_md_sidecar as w
import glob
archived = glob.glob(os.path.join('$main_root', 'openspec', 'changes', 'archive', '*-' + '$name'))
if archived:
    w(archived[0])
" 2>/dev/null || true

  # 9. (Moved to ship_archive.sh::archive_change_for_mode — single funnel for both modes)

  echo "✅ $name 已归档"

  # ── reflect_engine(ship): post-archive reflection hook ──
  # Non-blocking: failures here never affect the archive result.
  # Ship phase triggers on any unrecovered failure or execute error.
  if [ "${SKIP_WORKFLOW_REFLECTION:-}" != "1" ]; then
    local reflect_root
    reflect_root="${main_root:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
    REFLECT_ROOT="$reflect_root" python3 -c "
import os, sys, json
root = os.environ.get('REFLECT_ROOT', '.')
sys.path.insert(0, root)
try:
    from skills._lib.reflect_engine import ReflectEngine
    failures = []
    event_log_path = os.path.join(root, '.rddf', 'state', 'event_log.json')
    if os.path.isfile(event_log_path):
        with open(event_log_path) as f:
            events = json.load(f)
        for ev in events[-20:]:
            if ev.get('type') in ('unrecovered_failure', 'execute_error'):
                failures.append(ev)
    engine = ReflectEngine(phase='ship', project_root=root, timeout=10)
    result = engine.analyze(failures=failures)
    if result.action == 'propose_issue':
        print(f'🔍 Reflect: Ship phase detected failures.')
        print(f'   Fingerprint: {result.fingerprint}')
except Exception:
    pass  # non-blocking
" 2>/dev/null || true
  fi

  # 9. Post-archive cleanup hook (post-archive-cleanup-hook) + amend.
  # Non-blocking: fixes residual deleted tracked files (e.g. .rddf/plans/<name>.md)
  # left by the dispersed cleanup chain. Run after all archive git mutations.
  post_archive_cleanup "$main_root" "$name" || true

  # (reduce-archive-commit-noise v2.2.4+): cleanup 残留并入归档提交。
  # ⚠ fix-archive-moves-commit-and-amend-guard：旧实现无条件 amend ⇒ 当归档提交
  #   **缺席**（helper 失败 / SKIP 跳过）时，amend 会把清理删除折进**上一个无关提交**
  #   并重写其 SHA。⇒ 改为守卫：只有 HEAD 确实是本次归档提交才允许 amend，
  #   否则残留以独立提交落库（绝不改写既有提交）。
  _archive_amend_guard "$main_root" "$name" "${ARCHIVE_COMMIT_SHA:-}"

  # amend 之后回填 SHA（fix-archive-moves-commit-and-amend-guard AC-6）：
  # step 8（mark_iteration_archived）**保留原位** —— tasks.md sidecar 的注释明写
  # 「Must run AFTER step 8 … so the [x] count is taken from the original file」；
  # 但 amend 会重写提交 ⇒ step 8 写的 sha 悬空 ⇒ 此处用 overwrite 回填当前 HEAD。
  local _final_sha
  _final_sha="$(git -C "$main_root" rev-parse HEAD 2>/dev/null || echo "")"
  if [ -n "$_final_sha" ] && [ "$_final_sha" != "$archive_commit_sha" ]; then
    mark_iteration_archived "$name" "$main_root" "$_final_sha" "overwrite"
  fi

  # worktree-context-persistence: always land back in main repo so the
  # next bash call doesn't need a redundant `cd`.
  cd "$main_root" 2>/dev/null || true

  if [ "${_spec_len_rc:-0}" -eq 1 ]; then
    echo "❌ spec 体量门报红（归档已完成，更新冻结清单后重跑测试）" >&2
    return 9
  fi
  return 0
}

# mark_iteration_archived <name> <main_root> [archive_commit_sha]
#   Best-effort update of .rddf/state/iteration.json: mark the change
#   as archived with a timestamp. Never returns non-zero (callers should
#   not treat iteration tracking failure as archive failure).
#
#   Implementation: invokes the Python `skills._lib.iteration.post_archive`
#   module via a here-string. If the module is missing or the file is
#   unreadable, logs a warning and returns 0.
#
#   Path resolution: `skills/_lib/iteration.py` is a sibling of this
#   script, so the parent of $_LIB_DIR is the directory that contains
#   the `skills/` package. We insert that parent on sys.path.
# prune_planner_handoff_change <name> <main_root>
#
# 归档成功后，把该 change 从 `.planner-handoff.json` 的**两份名单**里剪掉：
# `awaiting_builder`（builder P0 的入队名单 —— 归档后仍留着会诱导对已归档 change
# 重跑 P0）与 `proposals_ready`（可立项候选名单 —— 归档后仍留着，推荐器会把已归档
# change 当作待立项候选）。
#
# 裁决（own-planner-handoff-archive-prune，2026-12-06）：**归档侧是唯一实现
# `proposals_ready` 清理的地方** —— 两份名单由同一个 Python 函数
# （`_lib/planner_handoff.py::prune_change_from_handoff`）一次剪掉；planner 写入侧
# 只做一次性自愈；读取侧不过滤 ⇒ 判据只有「archived 状态」一处。
#
# 契约：best-effort（失败不影响归档）、幂等、文件不存在/损坏时静默跳过。
prune_planner_handoff_change() {
  local name="${1:-}" main_root="${2:-}"
  [[ -z "$name" || -z "$main_root" ]] && return 0

  # 包根 = **包含 _lib/ 的目录**（不是仓库根）：本文件位于 <pkg>/_lib/ 下。
  local pkg_root
  pkg_root="$(cd "$_LIB_DIR/.." 2>/dev/null && pwd)"
  [[ -d "$pkg_root/_lib" ]] || return 0

  # 三态可区分（fix-archive-prune-log-escape）：
  #   无需剪枝 ⇒ 无输出；已剪枝 ⇒ stdout 成功消息；剪枝失败 ⇒ stderr 失败消息。
  # ⚠ python 载荷内**禁止出现单引号**：bash 的单引号字符串会被内层单引号提前
  #   闭合，python 就会收到裸标识符（历史事故：os.environ['CHANGE_NAME'] ⇒
  #   NameError ⇒ 剪枝成功却被误报成「剪枝跳过」）。变量一律先取局部变量 sid。
  PKG_ROOT="$pkg_root" MAIN_ROOT="$main_root" CHANGE_NAME="$name" python3 -c '
import os, sys
sys.path.insert(0, os.environ["PKG_ROOT"])
sid = os.environ["CHANGE_NAME"]
try:
    from _lib.planner_handoff import prune_change_from_handoff
except ImportError as exc:            # pragma: no cover - 布局异常时报告失败
    print(f"❌ planner-handoff 剪枝失败（模块不可用：{exc}）", file=sys.stderr)
    sys.exit(1)
try:
    pruned = prune_change_from_handoff(os.environ["MAIN_ROOT"], sid)
except Exception as exc:              # pragma: no cover - 记账失败不影响归档
    print(f"❌ planner-handoff 剪枝失败：{exc}", file=sys.stderr)
    sys.exit(1)
if pruned:
    print(f"♻️  planner-handoff: 已从 awaiting_builder / proposals_ready 移除 {sid}")
' || true
  return 0
}

mark_iteration_archived() {
  local name="${1:-}" main_root="${2:-}" archive_commit_sha="${3:-}" overwrite="${4:-}"
  [[ -z "$name" || -z "$main_root" ]] && return 0

  local iter_file="$main_root/.rddf/state/iteration.json"
  if [ ! -f "$iter_file" ]; then
    # No iteration state yet — nothing to update. This is normal for
    # projects that predate v2.0 or never ran propose with roadmap.
    return 0
  fi

  local skills_parent
  skills_parent="$(cd "$_LIB_DIR/../.." 2>/dev/null && pwd)"
  # ⚠ `_LIB_DIR/../..` 不是包含 `skills/` 的那一层（`_LIB_DIR/..` 才是）—— 主仓里
  # 靠 .pth 恰好命中同一棵树才没暴露；**linked worktree** 下它会回落到主仓副本
  # （同一模块两个版本 ⇒ 新增参数对不上，实测 TypeError）。⇒ 把包根也插入 sys.path，
  # 且排在前面（同一棵树 = 与本 shell 脚本一致）。
  local pkg_root
  pkg_root="$(cd "$_LIB_DIR/.." 2>/dev/null && pwd)"

  # v2.0.2 安全修复: bash 变量通过环境变量传递 (os.environ),
  # 不用 '$VAR' 直接拼到 Python 源码. 避免单引号路径/注入风险.
  if ! SKILLS_PARENT="$skills_parent" \
        RDD_PKG_ROOT="$pkg_root" \
        MAIN_ROOT="$main_root" \
        CHANGE_NAME="$name" \
        ARCHIVE_COMMIT_SHA="$archive_commit_sha" \
        OVERWRITE_SHA="$overwrite" \
        python3 -c '
import os, sys
for _p in (os.environ.get("RDD_PKG_ROOT") or "", os.environ["SKILLS_PARENT"]):
    if _p and _p not in sys.path:
        sys.path.insert(0, _p)
try:
    from skills._lib import iteration as it_mod
except ImportError as e:
    print(f"⚠️  iteration module unavailable: {e}", file=sys.stderr)
    sys.exit(0)
try:
    main_root = os.environ["MAIN_ROOT"]
    change_name = os.environ["CHANGE_NAME"]
    sha = os.environ.get("ARCHIVE_COMMIT_SHA") or None
    overwrite = (os.environ.get("OVERWRITE_SHA") or "") == "overwrite"
    warning = it_mod.post_archive.sync_iteration_after_archive(
        main_root, change_name, archive_commit_sha=sha,
        overwrite_archive_commit_sha=overwrite)
    if warning:
        print(f"⚠️  iteration.json update partial: {warning}", file=sys.stderr)
    else:
        print(f"✅ iteration.json: marked {change_name} as archived")
except Exception as e:
    print(f"⚠️  iteration.json update failed (archive still succeeded): {e}", file=sys.stderr)
    sys.exit(0)
'; then
    # python3 itself failed (not installed) — silently skip
    :
  fi
  return 0
}

# collect_l2_count_wrapper <name> <main_root>
#   Best-effort L2 count collection. Never propagates failure.
collect_l2_count_wrapper() {
  local name="${1:-}" main_root="${2:-}"
  [[ -z "$name" || -z "$main_root" ]] && return 0

  local skills_parent
  skills_parent="$(cd "$main_root/skills/../" 2>/dev/null && pwd)"
  [[ -z "$skills_parent" ]] && return 0

  SKILLS_PARENT="$skills_parent" \
    MAIN_ROOT="$main_root" \
    CHANGE_NAME="$name" \
    python3 -c '
import os, sys
sys.path.insert(0, os.environ["SKILLS_PARENT"])
try:
    from skills._lib.iteration.l2 import collect_l2_count
    warning = collect_l2_count(os.environ["MAIN_ROOT"], os.environ["CHANGE_NAME"])
    if warning:
        print(f"⚠️  {warning}", file=sys.stderr)
except Exception as e:
    print(f"⚠️  collect_l2_count failed (archive continues): {e}", file=sys.stderr)
' 2>/dev/null || true
  return 0
}

# commit_archive_moves <name> <main_root>
#   Stage + commit the 3 path trio created by `openspec archive <name>`:
#     - openspec/changes/<name>/            (deleted active change dir)
#     - openspec/changes/archive/           (new archive dir + contents)
#     - openspec/specs/                     (new main spec dir)
#   The path scope is intentionally strict (NOT `openspec/` whole) so we
#   never accidentally stage unrelated dirty files. Writes exactly 1
#   commit with subject `archive(<name>): archive completed`, matching
#   the convention established by 0d6ba45.
#
#   Honors opt-out via SKIP_ARCHIVE_AUTO_COMMIT=yes (callers can choose
#   to commit manually instead). Idempotent: clean working tree → exit
#   0 with no commit. On commit failure, runs `git reset HEAD` to roll
#   back the index pollution.
#
#   Returns 0 on success or skipped, 1 if `git add` or `git commit` fails.
#   Callers (archive_change + guide-ship.md lightweight path) typically
#   tolerate failure via `|| true` — the archive itself succeeded, only
#   the auto-commit failed, leaving moves for the human to handle.
commit_archive_moves() {
  local name="${1:-}" main_root="${2:-}"
  [[ -z "$name" || -z "$main_root" ]] && {
    echo "❌ commit_archive_moves 需要 name 和 main_root"; return 1;
  }

  if [ "${SKIP_ARCHIVE_AUTO_COMMIT:-no}" = "yes" ]; then
    echo "ℹ️  commit_archive_moves: SKIPPED (SKIP_ARCHIVE_AUTO_COMMIT=yes)"
    return 0
  fi

  # Honor git.openspec_tracked=false from .rddf/project.yaml (defense-in-depth:
  # any caller that invokes commit_archive_moves in a openspec_tracked=false
  # project will be safe even if the caller's own logic forgets to skip).
  # Per ADR-0036 M3 + complete-project-yaml-config-gaps spec
  # §archive-openspec-tracked-skip-git L246-262.
  if [ -f "$main_root/.rddf/project.yaml" ] && [ -f "$_LIB_DIR/project_config.sh" ]; then
    # shellcheck disable=SC1090
    source "$_LIB_DIR/project_config.sh"
    local _openspec_tracked
    _openspec_tracked=$(PROJECT_ROOT="$main_root" project_yaml_get "git.openspec_tracked" "true")
    if [ "$_openspec_tracked" = "false" ] || [ "$_openspec_tracked" = "False" ]; then
      echo "ℹ️  commit_archive_moves: SKIPPED (git.openspec_tracked=false)"
      return 0
    fi
  fi

  # 归档目的地（**本次 change 的归档副本** = essential artifact）被 .gitignore 覆盖
  # ⇒ git 不可能把它提交 ⇒ 可见地失败。
  # ⚠ 必须在下面的「工作区干净 ⇒ 早返回」**之前**判定：被 ignore 的内容不出现在
  # `git status --porcelain` 里 ⇒ 不查就会当成「无事可做」而静默跳过（失效链 A 的一种形态）。
  local _dest _ig
  for _dest in "$main_root"/openspec/changes/archive/*-"${name}"/; do
    [ -d "$_dest" ] || continue
    _ig="$(git -C "$main_root" status --porcelain -uall --ignored -- "${_dest#"$main_root"/}" 2>/dev/null | grep '^!!' || true)"
    if [ -n "$_ig" ]; then
      echo "❌ commit_archive_moves: 归档目的地 ${_dest#"$main_root"/} 被 .gitignore 覆盖 ⇒ 归档副本无法提交" >&2
      printf '%s\n' "$_ig" >&2
      return 1
    fi
  done

  # 脏检查必须针对 main_root（调用方 CWD 可能是别的仓库/worktree 的子目录）。
  # ⚠ 与下面的 `cd "$main_root"` **成对修改**：后续 `git add` 用相对路径，删掉 cd 会让 pathspec 失效。
  if [ -z "$(git -C "$main_root" status --porcelain 2>/dev/null)" ]; then
    return 0
  fi

  cd "$main_root" || { echo "❌ commit_archive_moves: cannot cd to $main_root"; return 1; }

  # Stage the 3 path trio: deleted active change dir, new archive dir, new spec dir.
  #
  # 逐路径 staging（fix-archive-moves-commit-and-amend-guard AC-1/AC-2/AC-3）：
  # git 的 pathspec 匹配是**全有或全无** —— 任一 pathspec 匹配不到**可 stage 内容**，
  # 整条 `git add` 就失败且**一个文件都不 stage**（实测 exit 128「did not match any
  # files」/ exit 1「The following paths are ignored」）。⇒ 逐路径判定 + 逐路径 add，
  # 失败时点名是哪条路径（旧的 `2>/dev/null` 把 git 的报错吞掉了，用户无从定位）。
  #
  # 判据 = **有可 stage 内容**（`git status --porcelain -uall -- <path>` 非空），
  # 不是「路径存在」：git 只索引文件 —— 空目录 add 返回 0 但零内容；被 .gitignore
  # 覆盖的目录 add 直接失败。
  #
  # ⚠ 旧注释曾声称「the `|| true` handles the case where the path doesn't exist」——
  #   那个 `|| true` 实际挂在 `git reset HEAD` 上，`git add` 失败就是整体失败（承诺不存在）。
  local _rel _err _st
  local _removed="openspec/changes/${name}/"
  local -a _add_paths=() _failed=()

  # ① 原 change 目录：仍在磁盘上 ⇒ 只 add；已被 openspec archive 移走**且仍被跟踪**
  #    ⇒ 用 `git rm -r --ignore-unmatch` 暂存其删除。⚠ 仅在目录**已不在磁盘上**时
  #    才用 git rm —— 目录还在时 git rm 会连工作区文件一起删（新增数据删除）。
  if [ -e "$_removed" ]; then
    if [ -n "$(git status --porcelain -uall -- "$_removed" 2>/dev/null)" ]; then
      _add_paths+=("$_removed")
    fi
  elif [ -n "$(git ls-files -- "$_removed" 2>/dev/null)" ]; then
    git rm -r --ignore-unmatch -- "$_removed" >/dev/null 2>&1 || true
  fi

  # ② archive 目录 + specs 目录
  for _rel in "openspec/changes/archive/" "openspec/specs/"; do
    _st="$(git status --porcelain -uall -- "$_rel" 2>/dev/null)"
    if [ -n "$_st" ]; then
      _add_paths+=("$_rel")
    elif [ -n "$(git status --porcelain -uall --ignored -- "$_rel" 2>/dev/null | grep '^!!' || true)" ]; then
      # 有内容但被 .gitignore 覆盖 ⇒ git add 不可能提交它 ⇒ **可见地告警**（点名路径），
      # 而不是静默跳过。⚠ 非致命：本次 change 的归档副本目的地被 ignore 的情形已在
      # 上面单独判定为致命（那里才是 essential artifact）。
      echo "⚠️  commit_archive_moves: ${_rel} 有被 .gitignore 覆盖的内容（不提交）" >&2
    fi
  done

  # ③ 逐路径 add（失败点名，git 的 stderr 透出）
  for _rel in "${_add_paths[@]}"; do
    if ! _err="$(git add -- "$_rel" 2>&1)"; then
      _failed+=("$_rel")
      printf '%s\n' "$_err" >&2
    fi
  done

  if [ "${#_failed[@]}" -gt 0 ]; then
    git reset HEAD >/dev/null 2>&1 || true
    echo "❌ commit_archive_moves: git add failed for: ${_failed[*]}" >&2
    return 1
  fi

  if ! git commit -m "archive(${name}): archive completed"; then
    git reset HEAD >/dev/null 2>&1 || true
    echo "❌ commit_archive_moves: git commit failed"
    return 1
  fi

  echo "✅ commit_archive_moves: archive(${name}) committed"
  # 供调用方做 amend 守卫（只有 HEAD == 本次归档提交才允许 amend）。
  # ⚠ 必须走 stdout（不能靠 shell 变量回传）：调用点可能是 subshell
  #   （quick_closeout.sh:348 的 `( cd "$root" && … )`）⇒ 变量赋值在子 shell 不可见，
  #   而命令替换的 stdout 会回到父 shell。
  echo "ARCHIVE_COMMIT_SHA=$(git rev-parse HEAD)"
  return 0
}

# _archive_amend_guard <main_root> <name> <archive_sha>
#   把 post_archive_cleanup 留下的 staged 残留落库（fix-archive-moves-commit-and-amend-guard）：
#   · archive_sha 非空且 == 当前 HEAD ⇒ 折进归档提交（amend，保持 archive 主体 message）
#   · 否则（归档提交缺席 / SKIP 跳过）⇒ 独立提交 `chore(archive-residue): <name>`
#     —— **绝不改写既有提交**（旧实现无条件 amend，会把删除折进上一个无关提交）
#   · 索引为空 ⇒ 什么都不做（⚠ 空索引 amend 也会重写提交 SHA ⇒ 必须先判）
#
#   返回 0 恒定（best-effort：残留落库失败不应把归档判成失败）。
_archive_amend_guard() {
  local main_root="${1:-}" name="${2:-}" archive_sha="${3:-}"
  [ -n "$main_root" ] || return 0

  # 退出码语义：0=无 staged 改动；1=有 staged 改动；其它=判定错误
  local _idx=0 _head
  git -C "$main_root" diff --cached --quiet >/dev/null 2>&1 || _idx=$?
  if [ "$_idx" -ne 1 ]; then
    if [ "$_idx" -ne 0 ]; then
      echo "⚠️  归档残留：无法判定索引状态（git diff --cached --quiet exit=$_idx）⇒ 不改写任何提交" >&2
    fi
    return 0
  fi

  _head="$(git -C "$main_root" rev-parse HEAD 2>/dev/null || echo "")"
  if [ -n "$archive_sha" ] && [ "$archive_sha" = "$_head" ]; then
    git -C "$main_root" commit --amend --no-edit -q || true
  else
    git -C "$main_root" commit -m "chore(archive-residue): ${name}" -q || true
  fi
  return 0
}

# close_issues_for_change_hook <name> <main_root>
#   ADR-0027 change-b: invoke the close hook after openspec archive succeeds.
#   Failure-tolerant by contract (the archive main flow already passed; the
#   hook only reports + auto-closes linked GitHub issues, never blocks it).
#   Returns 0 always so the `|| true` call site stays sound.
close_issues_for_change_hook() {
  local name="${1:-}" main_root="${2:-}"
  [[ -z "$name" || -z "$main_root" ]] && return 0

  if [ "${RDDF_REPORT_CLOSE_ON_ARCHIVE:-yes}" = "no" ]; then
    return 0
  fi

  local py_dir
  py_dir="$(cd "$main_root" && pwd)"
  if ! RDDF_CLOSE_CHANGE_NAME="$name" \
       RDDF_CLOSE_PROJECT_ROOT="$py_dir" \
       RDDF_NEW_VERSION="${RDDF_NEW_VERSION:-next}" \
       python3 -c "
import os, sys
sys.path.insert(0, os.environ['RDDF_CLOSE_PROJECT_ROOT'] + '/_lib')
from close_issues import close_issues_for_change
result = close_issues_for_change(
    os.environ['RDDF_CLOSE_CHANGE_NAME'],
    os.environ['RDDF_CLOSE_PROJECT_ROOT']
)
if result.closed:
    print(f'✅ closed {len(result.closed)} issue(s): {result.closed}')
if result.skipped:
    print(f'⏭  skipped (already closed): {result.skipped}')
if result.manual_links:
    for ref, url in result.manual_links:
        print(f'ℹ️  no push permission — close manually: {url}')
if result.errors:
    for err in result.errors:
        print(f'⚠️  {err}', file=sys.stderr)
" 2>/dev/null; then
    echo "⚠️  close_issues_for_change_hook: python invocation failed (non-blocking)"
  fi
  return 0
}

# reconcile [project_root]
#   Manual on-disk backfill: scan archive/ for entries missing iteration.json
#   archived_at, force-set them. Idempotent — safe to run multiple times.
reconcile() {
  local project_root="${1:-$PWD}"
  local archive_dir="$project_root/openspec/changes/archive"
  [ -d "$archive_dir" ] || { echo "❌ No archive dir at $archive_dir"; return 1; }

  echo "🔍 Scanning $archive_dir for stale iteration.json entries..."

  local skills_parent
  skills_parent="$(cd "$_LIB_DIR/../.." 2>/dev/null && pwd)"

  local fixed=0 skipped=0
  for d in "$archive_dir"/*/; do
    [ -d "$d" ] || continue
    local dir_name
    dir_name=$(basename "$d")
    # Strip the full date prefix `<YYYY>-<MM>-<DD>-` (11 chars). The
    # previous expansion `${dir_name#*-}` only stripped the FIRST `-`,
    # producing names like `08-16-foo` from `2026-08-16-foo`, which
    # then fed wrong names to force_mark_archived. Use Python here to
    # keep the parsing deterministic — bash parameter expansion for
    # multi-segment prefixes is fragile.
    local change_name
    change_name=$(SKILLS_PARENT="$skills_parent" \
                  DIR_NAME="$dir_name" \
                  python3 -c '
import os, re
dir_name = os.environ["DIR_NAME"]
m = re.match(r"^\d{4}-\d{2}-\d{2}-(.*)$", dir_name)
if m:
    print(m.group(1))
else:
    print(dir_name)  # legacy no-date-prefix form: pass through as-is
')
    [ -z "$change_name" ] && continue

    local result
    result=$(SKILLS_PARENT="$skills_parent" \
             MAIN_ROOT="$project_root" \
             CHANGE_NAME="$change_name" \
             python3 -c '
import os, sys
sys.path.insert(0, os.environ["SKILLS_PARENT"])
try:
    from skills._lib.iteration.repair import force_mark_archived
except ImportError:
    print("error:module")
    sys.exit(0)
modified = force_mark_archived(os.environ["MAIN_ROOT"], os.environ["CHANGE_NAME"])
print("fixed" if modified else "skipped")
' 2>/dev/null)
    case "$result" in
      fixed)   echo "  ✅ $change_name: fixed"; fixed=$((fixed+1)) ;;
      skipped) echo "  ⏭️  $change_name: already synced"; skipped=$((skipped+1)) ;;
      *)       echo "  ⚠️  $change_name: $result" ;;
    esac
  done

  echo ""
  echo "Summary: $fixed fixed, $skipped skipped"
}
