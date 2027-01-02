#!/usr/bin/env bats
# tests/integration/test_rdd_quick_isolation.bats
# Zero-pollution invariant tests for rdd-quick (per design.md D8).
#
# Hash-locks the four files that MUST remain byte-identical pre- and post-
# implementation. Captured at proposal time; assertion compares post-implementation
# state against the locked baseline.
#
# Per design.md D8 zero-pollution: this file NEVER writes to openspec/changes/
# or .rddf/wt/ and only READS the locked files.

load 'test_helper'

setup() {
    PROJECT_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
}

# Baseline sha256 values captured BEFORE any rdd-quick file was created.
# These are the pre-implementation state hashes.
# Note (2026-09-11): LOCKED_ARCHIVE_SH recaptured after bypass-audit-mechanism wired.
# Per the change: archive_gate_check's SKIP_RDD_VERIFIER branch now calls
# audit_bypass_log when RDDF_VERIFIER_BYPASS_REASON is set (per bypass-audit-mechanism
# improvement). The rdd-quick zero-pollution invariant (this test) is preserved:
# rdd-quick does NOT invoke archive_gate_check's SKIP_RDD_VERIFIER branch
# (rdd-quick is bypass-path per ADR-0047), so the byte change here is an additive
# audit hook with zero impact on rdd-quick's execution semantics.
# Note (2026-09-28): LOCKED_ARCHIVE_SH + LOCKED_RDD_PLANNER_ROLE_BLOCK recaptured
# again after a series of additive-only commits (29f1530 file-presence guard,
# c043e0b re-archive guard, 824b518 guide-polling回路). Per the same principle:
# rdd-quick zero-pollution invariant preserved (additive audit hooks +
# new owned boundaries, no rdd-quick execution semantics touched). This is the
# v2.1-fix-rdd-quick-archive-verifier-gaps baseline sync.
# Note (2026-12-06, own-planner-handoff-archive-prune): LOCKED_ARCHIVE_SH recaptured.
# The change renames the planner-handoff prune wrapper (`prune_planner_handoff_awaiting`
# -> `prune_planner_handoff_change`) and updates its embedded python payload to prune
# BOTH handoff lists via the single Python implementation
# (`_lib/planner_handoff.py::prune_change_from_handoff`). The rdd-quick zero-pollution
# invariant is preserved: rdd-quick never invokes the planner-handoff prune path, and
# the rdd-quick scaffolding itself is byte-identical.
# Note (2026-12-06): LOCKED_ARCHIVE_SH recaptured after fix-archive-prune-log-escape.
# The change touches ONE function only (`prune_planner_handoff_awaiting`): the
# embedded python payload no longer contains a single quote (it takes a local
# variable instead) and the three states are now distinguishable — nothing to
# prune (no output), pruned (success message on stdout), failed (failure message
# on stderr). The rdd-quick zero-pollution invariant is preserved: rdd-quick
# never invokes the planner-handoff prune path, and the rdd-quick scaffolding
# itself is byte-identical.
# Note (2026-11-14): LOCKED_ARCHIVE_SH recaptured after consolidate-verifier-state.
# The change touches ONE line group only: the verdict-cache path inside
# archive_gate_check (`.rddf/state/.ac-verdict-*` → `.rddf/state/verifier/.ac-verdict-*`,
# plus the matching user-facing message). The rdd-quick zero-pollution invariant is
# preserved: rdd-quick is the bypass path (per ADR-0047) and never reads a verdict
# cache — for it the gate's verdict lookup is a miss before and after the change.
# Pre-consolidation caches are not orphaned: `rddf rdd-verify` moves legacy files
# into the new namespace before the gate looks for them.
# Note (2026-11-16): LOCKED_ARCHIVE_SH recaptured after fix-p3-verifier-gate.
# The change touches ONE line group only: the `openspec_tracked=false` branch of
# archive_change gains `archive_gate_check` before `openspec archive` (it used to
# return 0 before reaching the gate at step 2.5). The rdd-quick zero-pollution
# invariant is preserved: rdd-quick archives via the same false branch only when
# openspec is untracked, and it is the bypass path (ADR-0047) — for it the gate's
# verdict lookup is now an explicit rejection instead of a silent pass, which is
# the fix itself. rdd-quick callers can still bypass with the audited
# SKIP_RDD_VERIFIER + RDDF_VERIFIER_BYPASS_REASON pair.
# Note (2026-11-16, fix-worktree-archive-path): LOCKED_ARCHIVE_SH recaptured once
# more. The change touches ONE line group: the tracked branch's gate call drops
# its `>/dev/null` so a refused archive states why (the openspec_tracked=false
# branch already behaved that way). rdd-quick still never reaches that call —
# it archives through the false branch, which is the bypass path (ADR-0047).
# Note (2026-12-03, fix-p0-improvement-change-name-coupling / ADR-0065 Decision 2):
# LOCKED_ARCHIVE_SH recaptured. The change touches ONE line group — the
# file-presence guard's improvement-file lookup: it now resolves the source via
# the builder handoff's `improvement_name` (a derived change has no same-named
# improvement file), falls back to the basename convention, and when neither
# resolves it EMITS A VISIBLE WARNING instead of letting `if [ -f ]` silently
# skip the whole guard. Guard semantics are unchanged: still WARN by default,
# still escalated only by RDDF_REQUIRE_FILES_PRESENT=yes, still skipped by
# SKIP_FILE_PRESENCE_CHECK. The rdd-quick zero-pollution invariant is preserved:
# rdd-quick is the bypass path (ADR-0047) and this guard only READS the
# improvement file — no rdd-quick execution semantics are touched.
# Note (2026-11-17, fix-verifier-gate-cache-root): LOCKED_ARCHIVE_SH recaptured.
# The change touches the AC-verification block of archive_gate_check only:
#   * the freshness anchor is now the implementation BRANCH TIP
#     (`git rev-parse --verify --quiet openspec/<change>`) instead of HEAD —
#     this is what openspec/specs/verifier-lifecycle/spec.md:98-100 already
#     requires ("Arbitrary execution root HEAD SHALL NEVER be used as an
#     archive authorization commit");
#   * the verdict cache is looked up in the gate root first and the canonical
#     state root second, and the integrity helper receives the two roots
#     explicitly instead of through one env var.
# rdd-quick zero-pollution invariant preserved: rdd-quick is the bypass path
# (ADR-0047) — it never writes a verdict cache, so for it the lookup is a miss
# (and then the audited bypass) before and after the change.
# Note (2026-11-18, fix-worktree-archive-branch-merge rework): LOCKED_ARCHIVE_SH
# recaptured (6th time). The change closes four implementation gaps against
# ADR-0061's signed-off contract: the call site now consumes the trunk gate's
# THREE states separately (state 2 = "cannot decide" must not be folded into a
# refusal), the ref-missing path no longer prints a merge command, a
# non-repository is classified as "cannot decide" instead of "branch missing",
# and the dirty-worktree guidance is forked by "the branch has commits or not".
# rdd-quick still never reaches those paths (it is the bypass path) ⇒ the
# invariant holds.
# Note (2026-11-17, fix-worktree-archive-branch-merge): LOCKED_ARCHIVE_SH
# recaptured. The change touches the AC-verification block and the cleanup
# helper of archive.sh: the freshness anchor is now the implementation branch
# tip, the verdict cache is looked up in the gate root first and the canonical
# state root second, a new `archive_premerge_check` (the "trunk gate") refuses
# an archive whose implementation branch is not merged, and the cleanup helper
# reports its three states instead of always printing success. rdd-quick still
# never reaches those paths (it is the bypass path) ⇒ the invariant holds.
# Note (2026-11-18): recaptured again by fix-lightweight-branch-and-archive,
# which adds the lightweight mode's branch helpers
# (`lightweight_branch_prepare` / `lightweight_commit_ownership_check`) to the
# same file. rdd-quick's own path is untouched.
# Note (2026-11-18, fix-archive-cleanup-tracked-false): recaptured (8th time).
# The change adds ONE call in `archive_change`: the `openspec_tracked: false`
# early-return branch now runs `post_archive_cleanup "$main_root" "$name"`
# (it previously ran only at step 9 of the tracked path, so in a tracked=false
# project the cleanup never ran and `.rddf/plans/<name>.md` survived its own
# archive). rdd-quick still never reaches `archive_change` at all (it is the
# bypass path — it never archives), so the invariant holds.
# Note (2026-11-30, fix-worktree-archive-artifact-integrity): LOCKED_ARCHIVE_SH recaptured.
# The change adds the worktree artifacts baseline/sync + the delta preflight to
# `_lib/archive.sh` (three new functions + the tracked=false/tracked=true
# wiring). It touches NO rdd-quick execution path: rdd-quick still archives
# through the openspec_tracked=false branch (the ADR-0047 bypass path), and the
# new preflight is a read-only guard (it copies the target spec into
# `.rddf/state/spec-backup/` and refuses a malformed delta) — it never writes
# into `skills/` or `.rddf/improvements/`, so the zero-pollution invariant holds.
# Note (2026-11-30, fix-planner-handoff-awaiting-builder-prune): LOCKED_ARCHIVE_SH recaptured.
# The change adds ONE read-only bookkeeping step to `_lib/archive.sh`:
# `prune_planner_handoff_awaiting` removes the archived change from
# `.planner-handoff.json::awaiting_builder` (it writes only that state file,
# never into `skills/` or `.rddf/improvements/`). It is a no-op for rdd-quick
# (whose queue is derived from disk, not from the handoff) => the
# zero-pollution invariant holds.
# Note (2026-12-18, fix-archive-gate-role-switch-guidance): LOCKED_ARCHIVE_SH
# recaptured. The only change to `_lib/archive.sh` is the no-valid-verdict-cache
# hint text (adds the `<change-name>` to `rddf rdd-verify <name>` and the real
# SKILL section name). Gate decision logic / exit codes / bypass semantics are
# untouched; rdd-quick still never calls this library directly => the
# zero-pollution invariant holds.
# Note (2026-12-18, fix-openspec-tracked-config-from-package-root): LOCKED_ARCHIVE_SH
# recaptured. The only change to `_lib/archive.sh` is the openspec_tracked config
# read: `project_config.sh` is now located from the package's own `_lib` dir
# (`$_LIB_DIR/project_config.sh`) instead of the target project's `_lib/`, and
# `project_yaml_get` is called with `PROJECT_ROOT="$main_root"` pinned (3 spots).
# Gate decision logic is untouched; rdd-quick still never calls this library
# directly (mode (a) delegates to `_lib/quick_closeout.sh`) => the
# zero-pollution invariant holds.
# Note (2026-12-04, fix-archive-artifact-sync-false-conflict): LOCKED_ARCHIVE_SH
# recaptured. The change adds ONE read-only precondition to the artifacts-sync
# conflict detection in `sync_worktree_artifacts`: when the main-repo copy and the
# worktree copy are byte-identical (including both-missing), the pair is judged
# "no real divergence" and the sync is a no-op instead of a conflict. The
# four-grid decision logic is otherwise untouched, and the change adds NO writes
# (the new path writes strictly less than before). rdd-quick itself still never
# reaches this function: `skills/rdd-quick/` references neither `archive_change` nor
# `sync_worktree_artifacts`. Since ADR-0067 mode (a) delegates archiving to the
# archive-side entry `_lib/quick_closeout.sh` (which DOES call into this library),
# the invariant is now stated as: the skill layer must not call it directly.
# => the zero-pollution invariant still holds.
# Note (2026-12-18, fix-worktree-merge-untracked-p0p1-artifacts): LOCKED_ARCHIVE_SH
# recaptured. The change adds ONE read-only preflight helper
# (`_merge_untracked_conflict_check`) plus two call sites (before `git merge` in
# `merge_feature_branch` and in `_premerge_refuse`'s unmerged guidance). No gate
# decision logic / exit codes / bypass semantics change, and rdd-quick never
# calls this library directly => the zero-pollution invariant still holds.
# Note (2026-12-22, align-gate-at-archive): LOCKED_ARCHIVE_SH recaptured. The
# change wires archive_alignment_gate + D7 0-AC exemption audit into
# archive_gate_check (call site before FORCE early-return). Gate decision
# logic for rdd-quick is untouched; rdd-quick never calls this library directly.
# Note (2026-12-25, archive-gate-bypass-audit + P3 debt gate): LOCKED_ARCHIVE_SH
# recaptured. The change (a) makes the archive gate's bypasses non-silent —
# SKIP_CHANGE_ALIGNMENT_GATE / SKIP_AC_VERIFICATION / SKIP_REVIEW_DEBT now need a
# reason and write a bypass-audit row — and (b) adds the P3 review-debt gate
# (registered-debt check over the committed delta). Gate decision logic for
# rdd-quick is untouched: rdd-quick never calls this library directly, and its
# mode (a) equivalent passes the reason + the `quick-mode-a` scope so the
# doctor does not count it as a user bypass.
# Note (2026-12-30, fix-archive-delta-target-guard): LOCKED_ARCHIVE_SH recaptured.
# The change adds ONE new function (`archive_delta_target_check`) plus TWO call
# sites, both placed before `openspec archive` (tracked=false and tracked=true
# branches of archive_change). It closes the leftover #4 of
# `fix-proposal-generator-output-fidelity`: the delta-target guard had no live
# caller, and its target resolution contradicted openspec's own rule.
# The gate decision logic is untouched — `archive_gate_check` is byte-identical,
# which is what this lock protects (rdd-quick must not alter the gate it
# bypasses). rdd-quick's zero-pollution invariant is preserved: this is not
# rdd-quick's work, and rdd-quick still never writes to openspec/changes/ or
# .rddf/wt/ and only reads the locked files. One behaviour change worth
# stating plainly: rdd-quick mode (a) archives through `_lib/quick_closeout.sh`,
# which now runs the same guard — it refuses a delta whose target capability
# does not exist, exactly as openspec itself would. rdd-quick's AC-verification
# bypass (SKIP_VERIFIER_CONTRACT / SKIP_AC_VERIFICATION, ADR-0067 D9) is
# untouched.
# The guard is IDEMPOTENT: a re-run after the change was archived finds no
# change dir (openspec archive MOVES it) and passes — without that, every
# "re-run converges" path in test_quick_closeout.bats would break (this was
# caught by that suite, not by this lock).
# Note (2027-01-01, fix-archive-moves-commit-and-amend-guard): LOCKED_ARCHIVE_SH
# recaptured. The change makes `commit_archive_moves` stage its 3 paths
# per-path (a single `git add` with 3 pathspecs fails atomically whenever one
# pathspec has no stageable content), reports the failing pathspec instead of
# swallowing it, and guards the post-cleanup amend: only HEAD == the archive
# commit may be amended, otherwise the residue is committed separately — no
# existing commit is rewritten. It also backfills `archive_commit_sha` after
# the amend and points the iteration import at this tree's package root.
# Gate decision logic is untouched: `archive_gate_check` is byte-identical
# (that is what this lock protects — rdd-quick must not alter the gate it
# bypasses). rdd-quick's zero-pollution invariant still holds: rdd-quick never
# calls this library directly, never writes to openspec/changes/ or .rddf/wt/,
# and its mode (a) path goes through `_lib/quick_closeout.sh` — which received
# the same amend guard (same rule, no new gate decision).
# Note (2027-01-02, fix-archive-chain-guardrails): recaptured. Adds:
#   (a) `refresh_tasks_snapshot_at_p3` called at the top of `archive_gate_check`
#       (bookkeeping only — the gate's pass/refuse decision logic is untouched);
#   (b) `spec_length_gate_run` right after `openspec archive` succeeds in both
#       `archive_change` branches (post-archive diagnostic; does not roll back
#       the archive and only maps to return code 9);
#   (c) return code 9 at the end of `archive_change` when that gate is red.
# rdd-quick's zero-pollution invariant still holds: it never calls this library
# directly and its mode (a) path goes through `_lib/quick_closeout.sh`.
LOCKED_ARCHIVE_SH="0fa368c3101e6888fd94f8e2f2a89d3203c336db3b15e202dfb5b279607d03a1"
# Note (2026-11-18, fix-path-anchoring-residue): recaptured (10th time). The only
# change to _lib/archive.sh is the SKIP_RDD_VERIFIER bypass audit: it now pins
# RDDF_PROJECT_ROOT to the canonical project root (${state_root:-$tasks_root})
# instead of inheriting the caller's cwd. Gate DECISION LOGIC is untouched —
# which is what this lock protects (rdd-quick must not alter the gate it bypasses).
# Role block of rdd-planner/SKILL.md (from `role:` through closing `---`).
# This is the structural-only hash that MUST be byte-identical after rdd-quick lands.
# LOCKED_RDD_PLANNER_ROLE_BLOCK: role: ... --- block sha256, captured post-ADR-0048
# (per ADR-0048 §Decision 2: planner 完全独占 roadmap, owns 块添加 features/phases/populate-state,
#  not_owns 块保持稳定). DRIFT after ADR-0048 implementation is EXPECTED; the
# baseline was recaptured after the planner-bootstrap code changes landed.
# Note (2026-09-28): recaptured to current value after 8cd4376 objective-aware
# planning + 21ff800 AUTO sentinel unify. Additive owns list changes only.
# Note (2026-11-23): recaptured after the two proposal index files moved into
# `.rddf/` (ADR-0026 namespace) — the owns entries now name the canonical
# `.rddf/improvement-{suggestions,approved}.md` paths instead of the project-root
# copies. Owns-list path correction only: no not_owns change, no rdd-quick
# execution semantics touched, so the zero-pollution invariant still holds.
LOCKED_RDD_PLANNER_ROLE_BLOCK="b70c01e44b88a21db86708fc637326665c9cf7dca7a0a6603c2c8ec29688dba9"



@test "rdd-quick: _lib/archive.sh sha256 unchanged" {
    [ -f "$PROJECT_ROOT/_lib/archive.sh" ]
    actual=$(sha256sum "$PROJECT_ROOT/_lib/archive.sh" | awk '{print $1}')
    [ "$actual" = "$LOCKED_ARCHIVE_SH" ] || {
        echo "_lib/archive.sh hash drifted: expected=$LOCKED_ARCHIVE_SH actual=$actual"
        false
    }
}

@test "rdd-quick: rdd-planner/SKILL.md role block sha256 unchanged" {
    [ -f "$PROJECT_ROOT/skills/rdd-planner/SKILL.md" ]
    # Extract the role block (from `role:` line through closing `---`).
    # Pipe directly to sha256sum so awk's trailing newline is preserved
    # (matching the locked baseline that was captured with `awk | sha256sum`).
    actual=$(awk '
        BEGIN { in_block = 0 }
        /^role:/ { in_block = 1 }
        in_block { print }
        /^---$/ && in_block { exit }
    ' "$PROJECT_ROOT/skills/rdd-planner/SKILL.md" | sha256sum | awk '{print $1}')
    [ "$actual" = "$LOCKED_RDD_PLANNER_ROLE_BLOCK" ] || {
        echo "rdd-planner role block hash drifted: expected=$LOCKED_RDD_PLANNER_ROLE_BLOCK actual=$actual"
        false
    }
}