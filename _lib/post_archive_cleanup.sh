#!/usr/bin/env bash
# _lib/post_archive_cleanup.sh
#
# post_archive_cleanup <project_root> <change_name>
#
# Idempotent post-archive cleanup. After openspec archive <change_name>
# finishes moving files, this hook:
#   1. Syncs improvement-approved.md — moves any approved entry whose
#      matching archive/<date>-<name>/ dir exists into the
#      "## 已实施" section (delegates to state.sh::sweep_implemented_proposals).
#   2. Scans `git status --porcelain` for residue
#   3. Classifies into 3 buckets: deleted-tracked (whitelist), modified-critical (whitelist),
#      other (untouched)
#   4. git rm -f deleted-tracked items
#   5. git add modified-critical items (does NOT auto-commit them)
#   6. Auto-commit only the rm bucket (commit subject: chore(post-archive): clean
#      residue from <change_name>); idempotent no-op when buckets empty
#
# Env vars:
#   SKIP_POST_ARCHIVE_CLEANUP=yes        — early-return 0 (escape hatch)
#   DRY_RUN_POST_ARCHIVE_CLEANUP=yes     — echo actions instead of running git
#
# Exit codes:
#   0 — always (idempotent / non-blocking)
#
# Root causes this hook fixes (see .rddf/improvements/post-archive-cleanup-hook.md
# and fix-proposal-approved-sync.md):
#   1. ship_archive.sh:256 cleanup_plan_file() uses rm -f instead of git rm
#   2. _lib/archive.sh:515 commit_archive_moves() only stages 3 paths, misses .rddf/
#   3. _lib/state.sh:452 check_dirty_key_files() is a sentinel that only warns
#   4. sweep_implemented_proposals is defined but no caller wired it
#      → improvement-approved.md drifts away from openspec/changes/archive/

set -uo pipefail

# Whitelist: deleted-tracked paths to git rm
_WHITELIST_DELETED_PATTERNS=(
  ".rddf/plans/"
  ".rddf/state/.arch-handoff.json.tmp"
  ".rddf/state/.plan-handoff.json.tmp"
  "openspec/changes/"
)

# Whitelist: modified-critical paths to git add (staged, not committed)
_WHITELIST_MODIFIED_PATTERNS=(
  "improvement-approved.md"
  "improvement-suggestions.md"
  ".rddf/improvement-approved.md"
  ".rddf/improvement-suggestions.md"
  "roadmap.md"
  ".rddf/roadmap.md"
)

# Check if a relative path matches any glob-style prefix in patterns.
_matches_prefix() {
  local path="$1"; shift
  for pat in "$@"; do
    case "$path" in
      ${pat}*) return 0 ;;
    esac
  done
  return 1
}

post_archive_cleanup() {
  local project_root="${1:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  local change_name="${2:-}"
  local dry_run="${DRY_RUN_POST_ARCHIVE_CLEANUP:-no}"
  local skip="${SKIP_POST_ARCHIVE_CLEANUP:-no}"

  if [ "$skip" = "yes" ]; then
    echo "⏭️  post_archive_cleanup: SKIPPED (SKIP_POST_ARCHIVE_CLEANUP=yes)"
    return 0
  fi

  cd "$project_root" || { echo "❌ post_archive_cleanup: cannot cd to $project_root" >&2; return 1; }

  # Sync improvement-approved.md with archive/ tree. Idempotent + non-blocking.
  # state.sh ships with this library, not with the project: in a user project
  # `_lib/` lives in the install tree (~/.agents/skills/_lib or
  # <project>/.opencode/skills/rdd-workflow/_lib). Prefer the project copy when
  # present (dev checkout), otherwise fall back to this library's own directory
  # — mirroring the _LIB_DIR self-discovery used by archive.sh.
  local _cleanup_lib_dir _state_sh=""
  _cleanup_lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"
  if [ -f "$project_root/_lib/state.sh" ]; then
    _state_sh="$project_root/_lib/state.sh"
  elif [ -n "$_cleanup_lib_dir" ] && [ -f "$_cleanup_lib_dir/state.sh" ]; then
    _state_sh="$_cleanup_lib_dir/state.sh"
  fi
  if [ -n "$_state_sh" ]; then
    # shellcheck source=/dev/null
    if ! source "$_state_sh"; then
      echo "⚠️  post_archive_cleanup: failed to source $_state_sh — skipping proposal sync" >&2
    fi
  else
    echo "⚠️  post_archive_cleanup: state.sh not found — skipping proposal sync" >&2
  fi
  if declare -f sweep_implemented_proposals > /dev/null 2>&1; then
    sweep_implemented_proposals "$project_root" || true
  fi
  # Ghost rows in the suggestions table: proposals that already moved into the
  # approved index (approved / implemented) but are still listed as 待审查.
  # The sweep existed but had NO caller ⇒ 28 such rows accumulated
  # (measured 2026-12-06). The archive cleanup is the natural caller: it
  # already syncs the approved index above.
  if declare -f sweep_stale_suggestions > /dev/null 2>&1; then
    sweep_stale_suggestions "$project_root" || true
  fi

  # Remove the change's plan file. It is per-change scratch, and the archive is
  # the last place that knows the change name — relying on "somebody already
  # deleted it" kept 104 stale plans for archived changes on disk.
  #
  # History: `cleanup_plan_file()` used to live in
  # skills/guide-ship/scripts/ship_archive.sh and disappeared with the v4 stage
  # merge (ADR-0043 / ADR-0044 / ADR-0048). The whitelist below only ever saw a
  # ` D` entry when something ELSE had deleted the file first, so the hook went
  # silent for exactly the case it was written for.
  local plan_rel=".rddf/plans/${change_name}.md"
  if [ -n "$change_name" ] && [ -e "$project_root/$plan_rel" ]; then
    if [ "$dry_run" = "yes" ]; then
      printf '   would remove %s\n' "$plan_rel"
    elif git -C "$project_root" ls-files --error-unmatch "$plan_rel" >/dev/null 2>&1; then
      git -C "$project_root" rm -f -- "$plan_rel" 1>/dev/null
      printf '🧹 removed plan file: %s\n' "$plan_rel"
    else
      rm -f -- "$project_root/$plan_rel"
      printf '🧹 removed untracked plan file: %s\n' "$plan_rel"
    fi
  fi

  # Build maps of basename → paths matching each bucket
  local modified_to_add=()
  local deleted_to_rm=()

  while IFS= read -r line; do
    # porcelain v1 format: XY <path>
    # X = index status, Y = worktree status
    local x="${line:0:1}" y="${line:1:1}"
    local path="${line:3}"
    [ -z "$path" ] && continue

    # Strip leading "renamed: " / "copied: " etc. prefix if any (defensive)
    case "$x$y" in
      ' D')   # deleted in worktree, not staged
        if _matches_prefix "$path" "${_WHITELIST_DELETED_PATTERNS[@]}"; then
          # openspec/changes/<name>/* requires archive-presence check to prevent
          # accidental deletion of active (non-archived) changes.
          case "$path" in
            openspec/changes/archive/*) ;;
            openspec/changes/*)
              name=$(echo "$path" | cut -d/ -f3)
              if compgen -G "openspec/changes/archive/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-$name" > /dev/null; then
                deleted_to_rm+=("$path")
              else
                echo "⚠️  skip $path (no archive/<date>-$name/)" >&2
              fi
              ;;
            *)
              deleted_to_rm+=("$path")
              ;;
          esac
        fi
        ;;
      'M '|'A '|' M')  # modified/added in index, or modified in worktree
        if _matches_prefix "$path" "${_WHITELIST_MODIFIED_PATTERNS[@]}"; then
          modified_to_add+=("$path")
        fi
        ;;
      'MM'|'AM'|'MD'|'MA')  # also modified in worktree
        if _matches_prefix "$path" "${_WHITELIST_MODIFIED_PATTERNS[@]}"; then
          modified_to_add+=("$path")
        fi
        ;;
    esac
  done < <(git status --porcelain)

  # Apply: git rm deleted bucket
  if [ "${#deleted_to_rm[@]}" -gt 0 ]; then
    if [ "$dry_run" = "yes" ]; then
      printf '   would git rm -f %s\n' "${deleted_to_rm[@]}"
    else
      git rm -f "${deleted_to_rm[@]}" 1>/dev/null
      printf '🧹 cleaned: %s\n' "${deleted_to_rm[@]}"
    fi
  fi

  # Apply: git add modified bucket (only staged, not committed)
  if [ "${#modified_to_add[@]}" -gt 0 ]; then
    if [ "$dry_run" = "yes" ]; then
      printf '   would git add %s\n' "${modified_to_add[@]}"
    else
      git add "${modified_to_add[@]}" 1>/dev/null
      printf '🧹 staged: %s\n' "${modified_to_add[@]}"
    fi
  fi

  # (reduce-archive-commit-noise v2.2.4+): 不再独立 commit cleanup —
  # 由 archive_change 主体 commit 通过 --amend 合并 cleanup stage,
  # 消除每个 archive 多个 commit 的 git history noise。
  # 阶段已 git rm + git add 完成,留给 caller amend。
  return 0
}

# Executed directly instead of sourced? Say so. Running this library with
# `bash` used to be a silent no-op with exit 0 — that failure mode is how the
# improvement-approved.md sync went missing (doctor proposal-section CRITICAL).
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  echo "❌ post_archive_cleanup.sh is a library, not a script." >&2
  echo "   source it, then call: post_archive_cleanup <project_root> <change_name>" >&2
  exit 2
fi
