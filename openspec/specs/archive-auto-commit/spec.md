# archive-auto-commit Specification

## Purpose
Auto-commit `openspec archive` file moves (deleted active change dir → `archive/<date>-<name>/`, new spec → main specs/) via `archive.sh::commit_archive_moves` helper. Eliminates the post-archive dirty-working-tree gap; fires from `guide-ship` skill entry point (worktree `archive_change` + lightweight Phase 3). Honors `SKIP_ARCHIVE_AUTO_COMMIT=yes` opt-out; idempotent on clean tree.

## Requirements

### Requirement: `archive.sh::commit_archive_moves <name> <main_root>` MUST stage + commit the archive paths

The `skills/_lib/archive.sh` library MUST expose a function `commit_archive_moves <name> <main_root>` that stages exactly 3 paths derived from the `openspec archive <name>` output (`openspec/changes/<name>/`, `openspec/changes/archive/`, `openspec/specs/`), creates exactly 1 git commit with message `archive(<name>): archive completed` after `openspec archive` succeeds and before any subsequent git operations, and returns 0 on success. The 3 paths MUST be staged per path: the helper SHALL `git add` only those that have stageable content, and SHALL stage the deletion of `openspec/changes/<name>/` via `git rm -r --ignore-unmatch` only when that directory no longer exists on disk and is still tracked; it SHALL NOT use `git rm` while the directory still exists on disk, and SHALL NOT widen the path scope beyond these 3 paths

#### Scenario: Normal path — helper produces archive commit
- **GIVEN** working tree has uncommitted changes from `openspec archive`
- **AND** `SKIP_ARCHIVE_AUTO_COMMIT` is unset
- **WHEN** `commit_archive_moves "my-change" /repo` is called
- **THEN** exactly 1 new commit is created with message `archive(my-change): archive completed`
- **AND** working tree becomes clean afterwards

#### Scenario: Idempotent — clean working tree is a no-op
- **GIVEN** working tree is already clean (archive already committed, or never had pending moves)
- **WHEN** `commit_archive_moves "my-change" /repo` is called
- **THEN** no commit is created
- **AND** function returns 0

#### Scenario: Opt-out via env var SKIP_ARCHIVE_AUTO_COMMIT=yes
- **GIVEN** working tree has uncommitted changes from `openspec archive`
- **AND** `SKIP_ARCHIVE_AUTO_COMMIT=yes` is exported
- **WHEN** `commit_archive_moves "my-change" /repo` is called
- **THEN** no commit is created
- **AND** no `git add` is run (working tree remains dirty for human review)
- **AND** function returns 0

#### Scenario: Pathspec matches nothing — archive commit still produced

- **WHEN** `openspec archive my-change --yes` has moved the change directory away and one of the 3 pathspecs matches no stageable file (never tracked by git, or covered by .gitignore)
- **THEN** exactly 1 commit with subject `archive(my-change): archive completed` is created, the archived copy under `openspec/changes/archive/` is contained in it, and the working tree is clean afterwards

### Requirement: `commit_archive_moves` MUST rollback `git add` on commit failure

The helper MUST run `git reset HEAD` to un-stage the paths it added whenever `git commit` fails (e.g. pre-commit hook rejection, GPG signing failure, index corruption), preventing index pollution. The same rollback MUST apply when staging itself fails: a pathspec that matches no stageable file, or that is covered by `.gitignore`, makes the whole `git add` fail without staging anything. Such a failure MUST be reported on stdout/stderr naming the offending pathspec — tolerating the failure (not aborting the ship flow) MUST NOT mean failing silently

#### Scenario: git commit fails → index rolled back
- **GIVEN** working tree has archive paths staged by the helper
- **WHEN** `git commit` exits non-zero
- **THEN** helper runs `git reset HEAD` to un-stage
- **AND** returns 1 (or whatever error propagation the script uses)
- **AND** human can retry commit manually

#### Scenario: Staging fails — failing pathspec reported, index rolled back, no commit rewritten

- **WHEN** `git add` fails because one of the 3 pathspecs matched no stageable file or is covered by `.gitignore`
- **THEN** the helper names the offending pathspec in its output, rolls the index back via `git reset HEAD`, creates no commit, and rewrites no existing commit

### Requirement: Commit message MUST match repo convention

The auto-commit message MUST be exactly `archive(<name>): archive completed`,
matching the existing repo convention established by commit `0d6ba45`
(`archive(status-guide-revision): archive completed — 56 tasks, 12 work-units, 50 bats green`).

#### Scenario: Commit subject line readable

- **WHEN** helper commits
- **THEN** `git log -1 --format=%s` outputs `archive(<name>): archive completed`
- **AND** the literal `<name>` is replaced with the actual change name (not escaped)

### Requirement: `archive_change` MUST call helper after `openspec archive`

The `skills/_lib/archive.sh::archive_change <name>` function MUST call `commit_archive_moves` after the `openspec archive` call succeeds and before the `cleanup_worktree_and_branch` call. The helper call MUST be tolerant to failure (the shell call MUST NOT abort the ship flow on helper failure): the file moves are still in the working tree, so the human can review/retry. When no archive commit was produced — because the helper failed, or because `SKIP_ARCHIVE_AUTO_COMMIT=yes` made it skip — the subsequent `post_archive_cleanup` and amend steps MUST NOT amend any existing commit: the residue SHALL be committed separately, the previous commit's SHA SHALL remain unchanged, and `iteration.json`'s `archive_commit_sha` SHALL equal the current HEAD

#### Scenario: archive_change ships cleanly
- **GIVEN** an active change `my-change` with archive-ready state
- **WHEN** `archive_change "my-change"` is invoked
- **THEN** merge succeeds + `openspec archive` succeeds + helper commits + worktree cleaned
- **AND** working tree is clean at end of function

#### Scenario: Archive commit absent — no existing commit is rewritten

- **WHEN** the helper did not produce an archive commit (it failed, or `SKIP_ARCHIVE_AUTO_COMMIT=yes` made it skip) and `post_archive_cleanup` has staged residue deletions
- **THEN** no existing commit is amended, the previous commit's SHA is unchanged, the residue is committed separately, and `iteration.json`'s `archive_commit_sha` equals the current HEAD

### Requirement: `rdd-builder` P3 lightweight mode MUST also call helper

The helper MUST be invoked from the Phase 3 lightweight archive section
in `skills/rdd-builder/scripts/phase3_archive.sh` (the inline `openspec
archive "$CHANGE_NAME" --yes` block) after the openspec call. The helper
source MUST be loaded if not already sourced.

#### Scenario: Lightweight archive produces auto-commit
- **NOTE** (re-pointed 2026-11-17, per ADR-0061): the subject was `skills/guide-ship.md`,
<!-- v4-residue:allow=history -->
  removed in the v4 stage merge (ADR-0043 / ADR-0044 / ADR-0048); the v4 equivalent is
  `skills/rdd-builder/scripts/phase3_archive.sh`. The obligation is unchanged — re-pointed,
  not retired.
- **NOTE** (2026-11-18, fix-lightweight-branch-and-archive): the lightweight branch now
  runs an enumerated sequence (AC gate → switch to the default branch → commit-ownership
  check → merge judgment → `openspec archive` → branch cleanup → this helper → iteration
  sync → post-archive cleanup). Calling the helper is CONDITIONAL on
  `git.openspec_tracked` being anything but `false` — the helper also short-circuits
  internally, and the 2×2 matrix pins both cells.

- **GIVEN** the builder handoff selected lightweight mode and the implementation branch
  carries at least one commit of its own
- **WHEN** lightweight archive runs (no worktree, inline `openspec archive`)
- **THEN** `commit_archive_moves` is called after `openspec archive`, PROVIDED
  `git.openspec_tracked` is not `false`
- **AND** working tree becomes clean (auto-committed)
- **AND** when `git.openspec_tracked` is `false` the helper is NOT called at all and the
  archive moves stay in the working tree
