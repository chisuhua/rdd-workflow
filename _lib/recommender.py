"""Single source of truth for the stage recommendation ladder.

ADR-0062: the ladder that answers "which stage runs next" lives here and
nowhere else. Two consumers import it:

- ``_lib/cli/guide_cmd.py``        — the ``rddf guide`` CLI
- ``_lib/workflow_synthesizer.py`` — ``rddf monitor`` / menu rendering

The third implementation (``skills/guide/scripts/scan-state.sh``, bash) was
archived with the skill per ADR-0063, so no second ladder can drift from
this one.

Behaviour is frozen to what ``guide_cmd._scan_state`` did before the
consolidation (ADR-0062 Decision 4). ``scan_state`` returns
``(action, reason, confidence)``; the CLI ignores ``confidence`` because its
output format has never carried one.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Optional, Tuple

from _lib.core import rddf_paths


def _read_json(path: Path) -> Optional[dict]:
    """Read a JSON file, returning None on missing/invalid.

    The top-level value MUST be a JSON object. A handoff whose content is
    an array (or any other non-dict) is not a valid handoff. Without this,
    a non-object handoff would be treated as "stage complete" by the
    consumers.
    """
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def openspec_worktrees(project_root: str) -> list[str]:
    """Return worktree paths that carry an ``openspec/*`` branch."""
    try:
        r = subprocess.run(
            ["git", "worktree", "list"],
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return []
    if r.returncode != 0:
        return []
    paths = []
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2].startswith("[openspec/"):
            paths.append(parts[0])
    return paths


def _worktree_has_incomplete_tasks(worktree_path: str) -> bool:
    """Return True if any tasks.md under the worktree has unchecked tasks."""
    wt = Path(worktree_path) / "openspec" / "changes"
    if not wt.is_dir():
        return False
    for tasks_md in wt.glob("*/tasks.md"):
        try:
            content = tasks_md.read_text()
        except OSError:
            continue
        if "- [ ]" in content:
            return True
    return False


def _has_committed_change_in_head(project_root: str) -> bool:
    """Return True if HEAD contains a committed openspec/changes/<name>/."""
    changes_dir = Path(project_root) / "openspec" / "changes"
    if not changes_dir.is_dir():
        return False
    for d in changes_dir.iterdir():
        if not d.is_dir() or d.name == "archive":
            continue
        try:
            r = subprocess.run(
                ["git", "show", f"HEAD:openspec/changes/{d.name}"],
                cwd=project_root,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            continue
        if r.returncode == 0:
            return True
    return False


def _count_active_changes(project_root: str) -> int:
    """Number of open changes on disk — both roots (main repo ∪ worktrees).

    ``planner-handoff-v1`` defines no ``active_changes`` field — reading it
    always resolved to 0 and made every v4 project look like a leftover.
    The filesystem cannot lie.

    A change that lives only in its ``openspec/<name>`` worktree is still
    open: counting the main repo alone would report "0 active changes" for a
    worktree-only change and send the ladder to build a brand-new change
    instead of continuing the one in flight.
    """
    from _lib.worktree_paths import list_change_names

    return len(list_change_names(project_root))


# ---------------------------------------------------------------------------
# v4 ladder signals (fix-v4-recommender-ladder-routing)
#
# Every helper below reuses an EXISTING single source — the terminal
# vocabulary lives in ``_lib.dashboard.improvement_status`` (its own docstring
# calls itself the single definition point), the improvement reader lives in
# ``_lib.state_reader``, the open-change list in ``_lib.worktree_paths``, the
# roadmap locations in ``_lib.core.rddf_paths``. No second copy here.
# ---------------------------------------------------------------------------

_APPROVED_ROW_RE = re.compile(r"\|\s*\[([^\]]+)\]\((?:\.rddf/)?improvements/")


def _approved_slugs(project_root: str) -> set:
    """Slugs listed in the approved-proposal ledger (empty when missing)."""
    path = Path(rddf_paths.approved_file(str(project_root)))
    if not path.is_file():
        return set()
    try:
        return set(_APPROVED_ROW_RE.findall(path.read_text(encoding="utf-8")))
    except OSError:
        return set()


def _improvement_statuses(project_root: str) -> list:
    """``[(name, 状态)]`` for every improvement file (``[]`` when unreadable)."""
    try:
        from _lib.state_reader import read_improvement_entries
        entries = read_improvement_entries(str(project_root))
    except Exception:
        return []
    return [
        (e.get("name", ""), e.get("status", ""))
        for e in entries
        if isinstance(e, dict) and e.get("name")
    ]


def _classify_status(status: str) -> Tuple[bool, str]:
    """Delegate to the EXISTING terminal classifier (single vocabulary)."""
    try:
        from _lib.dashboard.improvement_status import classify_improvement_status
    except Exception:
        return False, ""
    return classify_improvement_status(status or "")


def _pending_proposals(project_root: str) -> list:
    """Unreviewed proposals: non-terminal, not deferred, not yet approved.

    ``已推迟`` is NOT pending work for the ladder — the classifier labels it
    separately (``已推迟``) and a deferred item has a re-evaluation condition,
    not a next action. It stays visible in ``rddf status``.
    """
    approved = _approved_slugs(project_root)
    out = []
    for name, status in _improvement_statuses(project_root):
        if name in approved:
            continue
        terminal, label = _classify_status(status)
        if terminal or label == "已推迟":
            continue
        out.append(name)
    return sorted(out)


def _approved_without_change(project_root: str) -> list:
    """Approved proposals whose openspec change has not been created yet."""
    approved = _approved_slugs(project_root)
    try:
        from _lib.worktree_paths import list_change_names
        existing = set(list_change_names(project_root))
    except Exception:
        existing = set()
    out = []
    for name, status in _improvement_statuses(project_root):
        if name not in approved or name in existing:
            continue
        terminal, label = _classify_status(status)
        if terminal or label != "已批准":
            continue
        out.append(name)
    return sorted(out)


def _roadmap_file(project_root: str) -> Optional[str]:
    """Resolve the roadmap file: .rddf/ → arch-handoff custom → legacy root.

    Uses ``rddf_paths.candidates`` (the single source for the two locations)
    and keeps the ``arch-handoff.roadmap_path`` signal for older projects
    that configured a custom path.
    """
    cands = rddf_paths.candidates(str(project_root), "roadmap.md")
    if os.path.isfile(cands[0]):
        return cands[0]
    arch = _read_json(Path(project_root) / ".rddf" / "state" / ".arch-handoff.json")
    if arch is not None:
        rel = arch.get("roadmap_path")
        if isinstance(rel, str) and rel.strip():
            path = rel if os.path.isabs(rel) else os.path.join(str(project_root), rel)
            if os.path.isfile(path):
                return path
    if os.path.isfile(cands[1]):
        return cands[1]
    return None


def _verifier_pending(project_root: str) -> list:
    """Changes eligible for verification — the ``rddf rdd-verify`` queue.

    Reuses ``_lib.verifier.discovery.discover_eligible`` (tasks all ticked +
    disk status in {in_worktree, completed}). That口径 deliberately does NOT
    consult the verdict cache, so a change that passed verification but is not
    archived yet still reports here — same as ``rddf rdd-verify --dry-run``.
    """
    try:
        from _lib.verifier.discovery import discover_eligible
        return list(discover_eligible(Path(project_root)))
    except Exception:
        return []



def scan_state(project_root: str) -> Tuple[str, str, str]:
    """Run the priority ladder; return ``(action, reason, confidence)``.

    Consumes the v4 planner handoff (``.planner-handoff.json``); the v3
    handoff files are read only as a legacy fallback.

    Never raises for filesystem/git failures: helpers return safe defaults.
    """
    state_dir = Path(project_root) / ".rddf" / "state"
    arch_handoff = state_dir / ".arch-handoff.json"
    planner_handoff = state_dir / ".planner-handoff.json"
    # v3 legacy handoffs — read ONLY as fallback, never written by v4 stages
    v3_plan_handoff = state_dir / ".plan-handoff.json"
    v3_design_handoff = state_dir / ".design-handoff.json"

    arch = _read_json(arch_handoff)
    planner = _read_json(planner_handoff)
    v3_plan = _read_json(v3_plan_handoff)
    v3_design = _read_json(v3_design_handoff)

    # Effective planner marker: the v4 handoff wins; the v3 files are a
    # read-only legacy fallback. A corrupt file does not count as a marker.
    #
    # The marker KIND matters: a v3 DESIGN handoff means "design done,
    # change generation next"; a v3 PLAN handoff means "changes exist,
    # execution/cleanup next". They are different stages.
    planner_effective = planner
    marker_kind = "v4" if planner is not None else ""
    if planner_effective is None:
        if v3_plan is not None:
            planner_effective = v3_plan
            marker_kind = "v3-plan"
        elif v3_design is not None:
            planner_effective = v3_design
            marker_kind = "v3-design"
    if marker_kind and marker_kind != "v4":
        print(
            "⚠️  legacy v3 handoff detected (.plan-handoff.json / "
            ".design-handoff.json); migrate to .planner-handoff.json",
            file=sys.stderr,
        )

    # 1c. planner-handoff present but unparsable → planner not complete.
    #     MUST precede branch 1: branch 1 matches on "arch present + no
    #     effective marker", and a corrupt file yields no marker — so branch 1
    #     would always win and this diagnostic would be unreachable.
    if planner_handoff.is_file() and planner is None and arch is not None:
        return (
            "rdd-planner",
            "planner-handoff 损坏（JSON 无法解析）→ 视为 planner 未完成，回到 planner 阶段",
            "high",
        )

    # 1. arch-handoff present, no planner marker → planner stage
    #    1a. ADR<1 → rdd-arch (recover)
    if arch is not None and planner_effective is None:
        adr_count = int(arch.get("adr_count", 0) or 0)
        if adr_count < 1:
            return (
                "rdd-arch",
                "arch-done 未完成 (ADR 数量不足 → 回到 adr-create 阶段)",
                "high",
            )
        return (
            "rdd-planner",
            "arch-done 已完成 → 进入 planner 阶段（.planner-handoff.json 尚未生成）",
            "high",
        )

    # 2. planner marker present → builder
    if planner_effective is not None:
        if marker_kind == "v3-design":
            # v3 design semantics (pre-existing behaviour): design reviewed,
            # changes not generated yet → next is change generation.
            return ("rdd-builder", "design-done 已完成 → 进入变更生成", "high")

        active_count = 0
        if marker_kind == "v3-plan":
            # v3 plan semantics: the handoff carries an `active_changes` count
            active_count = int(planner_effective.get("active_changes", 0) or 0)
            if active_count == 0:
                return (
                    "rdd-builder",
                    "plan-handoff 残留 (无活跃 change -> 进入 ship 清理/归档)",
                    "high",
                )
        else:
            # v4 semantics: planner-handoff-v1 defines no `active_changes`
            # field ⇒ ladder on the machine-checkable v4 signals (ordered:
            # verifier → builder → planner → arch → fallback). Each `reason`
            # carries the signal identifier so the recommendation is auditable.
            pending_verify = _verifier_pending(project_root)
            if pending_verify:
                return (
                    "rdd-verifier",
                    f"已实现未归档 change 待验收: {', '.join(pending_verify)}",
                    "high",
                )
            awaiting = [str(x) for x in (planner_effective.get("awaiting_builder") or [])]
            if awaiting:
                try:
                    from _lib.worktree_paths import list_change_names
                    on_disk = set(list_change_names(project_root))
                except Exception:
                    on_disk = set()
                if on_disk & set(awaiting):
                    return (
                        "rdd-builder",
                        f"变更执行：awaiting_builder {', '.join(awaiting)}",
                        "high",
                    )
                return (
                    "rdd-builder",
                    f"变更生成：awaiting_builder {', '.join(awaiting)}",
                    "high",
                )
            approved_pending = _approved_without_change(project_root)
            if approved_pending:
                return (
                    "rdd-builder",
                    f"变更生成：已批准待建 change: {', '.join(approved_pending)}",
                    "high",
                )
            worktrees = openspec_worktrees(project_root)
            for wt in worktrees:
                if _worktree_has_incomplete_tasks(wt):
                    return ("rdd-builder", f"worktree 任务未完成: {wt}", "high")
            if worktrees:
                return ("rdd-builder", f"{len(worktrees)} 个 worktree 在跑", "medium")
            if _has_committed_change_in_head(project_root):
                return ("rdd-builder", "有已 commit 的 change 待建 worktree", "medium")
            pending = _pending_proposals(project_root)
            if pending:
                return (
                    "rdd-planner",
                    f"未审查提案 {len(pending)} 份: {', '.join(pending)}",
                    "high",
                )
            if _roadmap_file(project_root) is None:
                return (
                    "rdd-arch",
                    "无 roadmap.md（.rddf/roadmap.md 与 legacy 均缺失）→ 进入架构定义",
                    "high",
                )
            return (
                "rdd-planner",
                "无待验收、无待执行、无待审提案 ⇒ 回到 planner 起草下一批",
                "high",
            )

        # Cross-validate the v3 handoff against the filesystem: it claims
        # active changes but none exist on disk.
        if marker_kind == "v3-plan":
            fs_active = _count_active_changes(project_root)
            if fs_active == 0:
                return (
                    "rdd-arch",
                    f"plan-handoff stale (says {active_count} active, "
                    "but 0 in filesystem -> all archived)",
                    "high",
                )
        return ("rdd-builder", "变更生成已完成 → 进入变更执行", "high")

    # 3-5. worktree states (only reachable when no handoff exists at all)
    worktrees = openspec_worktrees(project_root)
    for wt in worktrees:
        if _worktree_has_incomplete_tasks(wt):
            return ("rdd-builder", "worktree 存在,任务未完成 → 继续执行", "medium")

    if worktrees:
        return (
            "rdd-builder",
            f"{len(worktrees)} 个 worktree 在跑（可能在分离终端）",
            "medium",
        )

    # 6. committed change in HEAD (no worktree yet)
    if _has_committed_change_in_head(project_root):
        return ("rdd-builder", "有已 commit 的 change 待建 worktree", "medium")

    # 7. no roadmap.md (v4-aware: .rddf/ → arch-handoff custom → legacy root)
    roadmap_path = _roadmap_file(project_root)
    if roadmap_path is None:
        roadmap_rel = "roadmap.md"
        if arch is not None:
            roadmap_rel = arch.get("roadmap_path") or "roadmap.md"
        return ("rdd-arch", f"无 {roadmap_rel} → 进入架构定义", "high")

    # 8. no openspec/changes/ directory
    if not (Path(project_root) / "openspec" / "changes").is_dir():
        return ("rdd-builder", "无 change → 进入变更生成", "high")

    # 9-10. improvement-suggestions.md (current format: Markdown table)
    improvements_dir = Path(project_root) / ".rddf/improvements"
    approved_path = Path(rddf_paths.approved_file(str(project_root)))

    pending = False
    if improvements_dir.is_dir():
        all_improvements = {f.stem for f in improvements_dir.glob("*.md")}
        approved = set()
        if approved_path.is_file():
            try:
                content = approved_path.read_text()
                approved = set(
                    re.findall(r"\|\s*\[([^\]]+)\]\((?:\.rddf/)?improvements/", content)
                )
            except OSError:
                pass
        if all_improvements - approved:
            pending = True

    if pending:
        return ("rdd-builder", "有未审查提案 → 进入设计阶段", "high")
    return ("rdd-builder", "无待创建 change → 准备 ship", "high")
