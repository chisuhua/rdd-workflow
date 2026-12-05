#!/usr/bin/env bash
# skills/rdd-doctor/scripts/doctor.sh
# Bash entry for rdd-doctor skill.
#
# Forwards all flags to a single Python process (doctor_main) that imports all
# 5 checkers. Sets RDDF_PROJECT_ROOT from git toplevel so checkers can resolve
# real _lib/ paths.

set -euo pipefail

if [ -z "${RDDF_PROJECT_ROOT:-}" ]; then
    # state root = canonical MAIN repo root (ADR-0033). The diagnostics read
    # the project REGISTRY (.rddf/state/), which a linked worktree never
    # carries — resolving to the worktree root reported every registry file as
    # missing (CRITICAL). Reuse `_lib/worktree.sh::main_repo_root`.
    _rddf_state_root() {
        local pkg
        pkg="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../../.." 2>/dev/null && pwd)"
        if [ -n "$pkg" ] && [ -f "$pkg/_lib/worktree.sh" ]; then
            # shellcheck source=/dev/null
            . "$pkg/_lib/worktree.sh"
            main_repo_root
        else
            git rev-parse --show-toplevel 2>/dev/null || pwd
        fi
    }
    PROJECT_ROOT="${PROJECT_ROOT:-$(_rddf_state_root)}"
    export RDDF_PROJECT_ROOT="$PROJECT_ROOT"
fi

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
export RDDF_PROJECT_ROOT
exec python3 "$SCRIPT_DIR/doctor_main.py" "$@"