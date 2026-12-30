"""_lib/propose_change.py — helpers for propose.md Phase 4.

Extracted from inline PYEOF heredocs in propose.md lines 443-796
(P0-1 refactor, Metis plan 2026-07-16). Each function preserves the
exact behavior of the corresponding inline block, including output
strings and exception handling.
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Optional

from skills._lib.core import rddf_paths

# 仓根自举：`_lib.issue_refs` 在仓根下（direct `python3 <this file>` 运行时仓根不在 sys.path）
if str(Path(__file__).resolve().parents[3]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from _lib.issue_refs import issue_refs_fragment  # noqa: E402


def set_suggestion_status(
    project_root: str, name: str, new_status: str
) -> bool:
    """Update status field for matching entry in improvement-approved.md.
    
    improvement-approved.md is a Markdown table. Status update modifies
    the table row to reflect the new status.
    Returns True if updated, False if file missing or name not found.
    """
    import re
    path = rddf_paths.approved_file(project_root)
    if not os.path.exists(path):
        return False
    
    with open(path) as f:
        content = f.read()
    
    # Find the row with this name
    pattern = rf'\| \[{re.escape(name)}\]\([^)]+\) \| (\S+) \| ([^|]*) \| ([^|]*) \|'
    match = re.search(pattern, content)
    if not match:
        return False
    
    # Replace the row - add status annotation
    old_row = match.group(0)
    # For "in_progress", we add a status note; for "completed", we move to completed section
    if new_status == "completed":
        # Move to completed section
        from datetime import date
        completed_row = f"| [{name}](.rddf/improvements/{name}.md) | {match.group(1)} | {date.today().isoformat()} |"
        content = content.replace(old_row + "\n", "")
        if "## 已实施" in content:
            content = content.replace("## 已实施\n\n", f"## 已实施\n\n{completed_row}\n")
        else:
            content += f"\n{completed_row}\n"
    elif new_status == "in_progress":
        # Add in-progress marker
        new_row = f"| [{name}](.rddf/improvements/{name}.md) | {match.group(1)} | {match.group(2)} | {match.group(3)} (in_progress) |"
        content = content.replace(old_row, new_row)
    
    try:
        with open(path, "w") as f:
            f.write(content)
        return True
    except OSError:
        return False


def _detect_default_schema(project_root: str) -> str:
    """Read ``openspec/config.yaml``'s ``defaultSchema``, default ``spec-driven``.

    Used only when the openspec CLI did not create ``.openspec.yaml`` for us
    (CLI missing / failed), so the file we write still satisfies the CLI's
    metadata contract (``schema`` is a REQUIRED string — omitting it makes
    ``openspec status`` / ``validate`` / ``instructions`` / ``archive`` fail).
    """
    config_path = os.path.join(project_root, "openspec", "config.yaml")
    try:
        with open(config_path, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*defaultSchema:\s*(\S+)", line)
                if m:
                    return m.group(1).strip("'\"")
    except OSError:
        pass
    return "spec-driven"


def _ensure_openspec_metadata(
    change_dir: str, project_root: str, skip_specs: bool
) -> None:
    """Create or MERGE ``.openspec.yaml`` instead of overwriting it.

    ``openspec new change`` writes ``{schema, created}`` and every CLI command
    that reads change metadata requires ``schema``. The previous implementation
    overwrote the file with ``name: <change>`` — ``name`` is not even a known
    key, and losing ``schema`` made ``openspec status --change`` error out on
    every skeleton this skill produced.

    Merging keeps the CLI's keys intact and only adds the one marker the CLI
    cannot infer (``skip_specs`` for doc-only/test-only changes).
    """
    path = os.path.join(change_dir, ".openspec.yaml")
    lines: list[str] = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []

    if not any(re.match(r"\s*schema:\s*\S", ln) for ln in lines):
        # CLI absent/failed (or file missing): write a minimal VALID metadata.
        prefix = [f"schema: {_detect_default_schema(project_root)}"]
        if not any(re.match(r"\s*created:\s*\S", ln) for ln in lines):
            from datetime import date

            prefix.append(f"created: {date.today().isoformat()}")
        lines = prefix + lines
        # Drop a legacy `name:` key written by older versions: the CLI ignores it
        # and warns about unrecognized keys on validate.
        lines = [ln for ln in lines if not re.match(r"\s*name:\s*", ln)]

    if skip_specs and not any(re.match(r"\s*skip_specs:\s*", ln) for ln in lines):
        lines.append("skip_specs: true")

    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines).rstrip("\n") + "\n")
    except OSError as e:
        print(f"⚠️  写入 .openspec.yaml 失败: {e}", file=sys.stderr)


def create_skeleton_change(
    project_root: str,
    name: str,
    current_phase: str,
    category: str,
    priority: str,
    parent_feature: Optional[str] = None,
) -> bool:
    # verifier-v2-hardening Phase 7 (oracle Q3): surface scheduled-removal
    # skills so proposers see the deprecation timeline before drafting.
    # Non-blocking — informational only. Use sys.stdout to keep output
    # visible in subprocess contexts where bats captures stderr.
    try:
        from _lib.planner_deprecation import scan_deprecated_skills, render_suggestion_block
        skills_dir = Path(project_root) / "skills"
        deprecated = scan_deprecated_skills(skills_dir)
        if deprecated:
            sys.stdout.write(render_suggestion_block(deprecated))
            sys.stdout.flush()
    except Exception as e:  # noqa: BLE001 — never block propose on deprecation scan
        print(f"⚠️  deprecation scan failed: {e}", file=sys.stderr)
    """Create minimal skeleton artifacts for a change (propose.md lines 486-551).

    Writes:
    - openspec/changes/<name>/proposal.md (Why + What Changes skeleton)
    - openspec/changes/<name>/roadmap-meta.yaml
    - iteration.json (status=planned) - graceful skip on ImportError

    Returns True on full success, False if proposal/yaml write failed.
    Matches original inline behavior, except for the openspec CLI contract:
    - ``openspec new change`` runs BEFORE the directory is created (the CLI
      refuses an existing directory) and its exit code / stderr is surfaced;
    - a missing/failing CLI degrades to writing the skeleton by hand instead of
      raising ``FileNotFoundError``;
    - ``.openspec.yaml`` is merged, never overwritten (dropping ``schema``
      breaks ``openspec status`` / ``validate`` / ``archive``).
    - All output strings ("📦 Skeleton mode:", "  ✅ iteration.json updated:",
      "⚠️  iteration.json update failed (non-fatal):")

    When ``parent_feature`` is provided, it is written to both roadmap-meta.yaml
    and iteration.json so the change groups under the named feature without
    requiring a ``feature-`` name prefix. The reserved synthetic key
    ``__ungrouped__`` is rejected with ``ValueError``.
    """
    import os
    import subprocess

    if parent_feature == "__ungrouped__":
        raise ValueError(
            "parent_feature='__ungrouped__' is reserved (synthetic feature key); "
            "use a real feature name or omit parent_feature"
        )

    change_dir = os.path.join(project_root, "openspec", "changes", name)

    # Idempotency guard: a pre-existing proposal.md means the change was
    # already created; re-running must skip, never clobber artifacts.
    proposal_path = os.path.join(change_dir, "proposal.md")
    if os.path.exists(proposal_path):
        print(
            f"⚠️  Change '{name}' 已存在 (proposal.md), 跳过创建 (幂等保护)",
            file=sys.stderr,
        )
        return False

    # Delegate creation to the openspec CLI: it owns the change directory and
    # writes the `.openspec.yaml` metadata (schema/created) that every other CLI
    # command reads. It MUST run BEFORE the directory exists — `openspec new
    # change` refuses a pre-existing directory ("already exists"), and the old
    # code pre-created it, so the CLI never actually ran and its failure was
    # swallowed (capture_output, no rc check).
    try:
        proc = subprocess.run(
            ["openspec", "new", "change", name],
            cwd=project_root,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        # Doc'd degradation (AGENTS.md): no CLI ⇒ write the skeleton by hand
        # rather than crashing. `_ensure_openspec_metadata` below fills in a
        # valid `schema` so the change is still readable by the CLI later.
        print(
            "⚠️  openspec CLI 未找到，改为手写骨架"
            "（metadata 仍按 CLI 契约写 schema，事后可被 openspec 读取）",
            file=sys.stderr,
        )
    except OSError as e:
        print(f"⚠️  openspec new change 调用失败: {e}", file=sys.stderr)
    else:
        if proc.returncode == 0:
            if "no OpenSpec root was found" in (proc.stdout or ""):
                print(
                    "⚠️  当前项目没有 openspec 根，CLI 已自动创建 openspec/。"
                    "建议运行 `openspec init` 完成初始化",
                    file=sys.stderr,
                )
        else:
            detail = (proc.stderr or proc.stdout or "").strip().splitlines()
            first = detail[0] if detail else "(no output)"
            print(
                f"⚠️  openspec new change 失败 (rc={proc.returncode}): {first}",
                file=sys.stderr,
            )

    # The CLI creates the directory; create it ourselves when it could not run
    # (missing/failing CLI) so the artifacts below still get written.
    os.makedirs(change_dir, exist_ok=True)

    # Extract change_type from .rddf/improvements head (D6 — feature/test-only/doc-only/refactor)
    ct = "feature"
    improvements_path = os.path.join(project_root, ".rddf/improvements", f"{name}.md")
    if os.path.exists(improvements_path):
        m = re.search(r"\*\*类型\*\*:\s*([^|\n]+)", open(improvements_path).read())
        if m:
            ct = m.group(1).strip()

    # Fallback: read parent_feature from **特性** head field when not provided.
    # add-proposal-deps-and-features defined 特性 as the design-time feature tag,
    # but explicit parent_feature argument always wins (param beats file).
    if parent_feature is None and os.path.exists(improvements_path):
        # Restrict to first 8 lines: body often mentions 特性 as an example.
        head_lines = open(improvements_path).readlines()[:8]
        m_pf = re.search(r"\*\*特性\*\*:[ \t]*([^|\n]+)", "".join(head_lines))
        if m_pf:
            parent_feature = m_pf.group(1).strip()

    # Validate parent_feature against existing features (validate-feature-name)
    # Warning by default (non-blocking), STRICT_FEATURE_VALIDATION=yes exits with code 2
    if parent_feature:
        existing_features = _collect_existing_features(project_root)
        if parent_feature not in existing_features:
            listed = sorted(existing_features)[:10]
            suffix = (
                f" (and {len(existing_features) - 10} more)"
                if len(existing_features) > 10
                else ""
            )
            msg = (
                f"⚠️  parent_feature='{parent_feature}' not in existing features "
                f"{listed}{suffix}. Possible typo — verify spelling or use an "
                f"existing feature name. Set STRICT_FEATURE_VALIDATION=yes to "
                f"block on typo."
            )
            print(msg, file=sys.stderr)
            if os.environ.get("STRICT_FEATURE_VALIDATION") == "yes":
                sys.exit(2)

    # v1.7.0+: doc-only/test-only changes can use skip_specs: true in .openspec.yaml
    skip_specs = ct in ("doc-only", "test-only")

    # Write minimal proposal.md
    proposal_path = os.path.join(change_dir, "proposal.md")
    try:
        with open(proposal_path, "w") as f:
            f.write("## Why\n\n")
            f.write("<skeleton motivation - 1-2 sentences>\n\n")
            f.write("## What Changes\n\n")
            f.write("- <file path or module affected>\n")
            f.write("- <file path or module affected>\n")
    except OSError:
        return False

    # .openspec.yaml: MERGE into the file the CLI wrote (schema/created), only
    # adding the skip_specs marker the CLI cannot infer. Overwriting it dropped
    # `schema`, which made `openspec status`/`validate` error on every skeleton.
    _ensure_openspec_metadata(change_dir, project_root, skip_specs)

    # Write minimal roadmap-meta.yaml
    yaml_path = os.path.join(change_dir, "roadmap-meta.yaml")
    try:
        # Extract change_type from .rddf/improvements head (D6 — feature/test-only/doc-only/refactor)
        ct = "feature"
        improvements_path = os.path.join(project_root, ".rddf/improvements", f"{name}.md")
        if os.path.exists(improvements_path):
            m = re.search(r"\*\*类型\*\*:\s*([^|\n]+)", open(improvements_path).read())
            if m:
                ct = m.group(1).strip()

        # 顶层 issue 关联键（ADR-0027 §6.3）—— 同一份 helper 产物（design D-C）
        issue_keys = issue_refs_fragment(improvements_path) if os.path.exists(improvements_path) else ""

        with open(yaml_path, "w") as f:
            if issue_keys:
                f.write(issue_keys)          # ← 顶层（未缩进）
            f.write('roadmap:\n')
            f.write(f'  phase: "{current_phase}"\n')
            f.write(f'  category: "{category}"\n')
            f.write(f'  priority: "{priority}"\n')
            f.write(f'  change_type: "{ct}"\n')
            f.write('  gate_checklist: []\n')
            f.write('  cross_phase_deps: []\n')
            f.write('  manual_deps: []\n')
            f.write('  manual_blocks: []\n')
            pf_yaml = f'"{parent_feature}"' if parent_feature else "null"
            f.write(f'  parent_feature: {pf_yaml}\n')
            f.write('  category_validation:\n')
            f.write('    valid: true\n')
            f.write('    reason: ""\n')
    except OSError:
        return False

    # Update iteration.json (graceful skip)
    try:
        from skills._lib import iteration as it_mod
        data = it_mod.load(project_root)
        kwargs = {
            "name": name,
            "status": "planned",
            "phase": None,
            "category": None,
            "priority": None,
        }
        if parent_feature is not None:
            kwargs["parent_feature"] = parent_feature
        data = it_mod.add_or_update_change(data, **kwargs)
        it_mod.save(project_root, data)
        print(f"  ✅ iteration.json updated: {name} status=planned")
    except ImportError as e:
        print(f"⚠️  iteration 模块不可用, 跳过: {e}", file=sys.stderr)
    except Exception as e:
        print(f"⚠️  iteration.json update failed (non-fatal): {e}", file=sys.stderr)

    try:
        from _lib.propose_cross_repo_hooks import (
            detect_hub_scope,
            inject_hub_rfc_placeholder,
            update_cross_repo_cache,
        )
        hub_scopes = detect_hub_scope(change_dir)
        cached = update_cross_repo_cache(name, hub_scopes, cache_path=Path(os.path.join(project_root, ".rddf/state/.cross-repo-deps-cache.json")))
        if cached:
            current = open(proposal_path, encoding="utf-8").read()
            new_text = inject_hub_rfc_placeholder(current, cached)
            if new_text != current:
                with open(proposal_path, "w", encoding="utf-8") as f:
                    f.write(new_text)
                print(f"  ✅ Hub RFC placeholder inserted: {len(cached)} scope(s)")
    except Exception as e:
        print(f"⚠️  cross-repo detection failed (non-blocking): {e}", file=sys.stderr)

    print(f"✅ Skeleton created: {name}")
    return True

def update_roadmap_meta(
    project_root: str,
    name: str,
    current_phase: str,
    change_category: str,
    priority: str,
    valid_categories: str,
    parent_feature: Optional[str] = None,
    change_type: Optional[str] = None,
) -> bool:
    """Update roadmap-meta.yaml for a change (propose.md lines 617-686).

    Looks up phase/category from improvement-suggestions.md, falls back to
    arguments. ALWAYS falls back to 'general' on invalid category (matches
    original inline behavior at line 671 which hard-codes
    CHANGE_CATEGORY='general' regardless of valid_categories).
    Returns False if openspec/changes/<name>/ doesn't exist or yaml write fails.

    When ``parent_feature`` is provided, it is written to roadmap-meta.yaml
    so the change groups under the named feature. ``None`` writes ``null``
    (explicit no-feature affiliation).

    ``change_type``: one of 'feature' (default), 'test-only', 'doc-only',
    'refactor-only'. Controls delta-check behavior during archive.
    """
    import os
    change_dir = os.path.join(project_root, "openspec", "changes", name)
    if not os.path.isdir(change_dir):
        return False

    # Lookup phase/category from improvement-suggestions.md (matches lines 622-658)
    suggestions_path = rddf_paths.suggestions_file(project_root)
    lookup_phase = current_phase
    lookup_category = change_category
    try:
        with open(suggestions_path) as f:
            entries = json.load(f)
        if isinstance(entries, list):
            for entry in entries:
                if isinstance(entry, dict) and entry.get("name") == name:
                    if entry.get("phase"):
                        lookup_phase = entry["phase"]
                    if entry.get("category"):
                        lookup_category = entry["category"]
                    break
    except (FileNotFoundError, json.JSONDecodeError):
        pass  # fall back to arguments

    # Validate category (matches lines 660-672)
    valid_cat_set = set()
    for line in (valid_categories or "").split("\n"):
        if ":" in line:
            valid_cat_set.add(line.split(":")[0].strip())

    if lookup_category not in valid_cat_set:
        # ALWAYS fallback to "general" regardless of valid_categories content.
        # Matches original inline behavior at propose.md line 671.
        print(
            f"⚠️  Change '{name}' 的分类 '{lookup_category}' "
            f"不在当前阶段 '{current_phase}' 的有效分类中"
        )
        print(f"   有效分类: {' '.join(sorted(valid_cat_set))}")
        lookup_category = "general"

    # Write roadmap-meta.yaml (matches lines 675-685)
    yaml_path = os.path.join(change_dir, "roadmap-meta.yaml")
    ct = change_type if change_type else "feature"
    # 顶层 issue 关联键（ADR-0027 §6.3）—— 与骨架分支共用同一份 helper 产物（design D-C）
    improvements_path = os.path.join(project_root, ".rddf", "improvements", f"{name}.md")
    issue_keys = issue_refs_fragment(improvements_path) if os.path.exists(improvements_path) else ""
    try:
        with open(yaml_path, "w") as f:
            if issue_keys:
                f.write(issue_keys)          # ← 顶层（未缩进）
            f.write('roadmap:\n')
            f.write(f'  phase: "{lookup_phase}"\n')
            f.write(f'  category: "{lookup_category}"\n')
            f.write(f'  priority: "{priority}"\n')
            f.write(f'  change_type: "{ct}"\n')
            f.write('  gate_checklist: []\n')
            f.write('  cross_phase_deps: []\n')
            f.write('  manual_deps: []\n')
            f.write('  manual_blocks: []\n')
            pf_yaml = f'"{parent_feature}"' if parent_feature else "null"
            f.write(f'  parent_feature: {pf_yaml}\n')
            f.write('  category_validation:\n')
            f.write('    valid: true\n')
            f.write('    reason: ""\n')
    except OSError:
        return False

    print(f"  已创建: roadmap-meta.yaml (phase: {lookup_phase}, category: {lookup_category}, type: {ct})")
    return True


def update_roadmap_state(
    project_root: str,
    name: str,
    change_phase: str,
    change_category: str,
) -> Optional[bool]:
    """Update roadmap-state.json with the new change (propose.md lines 688-711).

    Uses existing roadmap_state.update_change_count helper. Gracefully skips
    when state file is missing, or phase/category doesn't exist in state
    (matches original inline behavior at lines 707-709 which catches
    FileNotFoundError, json.JSONDecodeError, KeyError).

    Per baseline verification (2026-07-16): update_change_count is a
    SILENT no-op when phase/category is missing — does NOT raise KeyError.
    Therefore we explicitly check state BEFORE calling, and read state
    AFTER to detect silent no-op. Returns False on no-op (not raised).

    Returns True on actual update, False/None on graceful skip.
    """
    import os
    import sys
    state_file = os.path.join(project_root, ".rddf", "state", "roadmap-state.json")
    if not os.path.isfile(state_file):
        print("  ⚠️  roadmap-state.json 不存在, 跳过 roadmap state 更新")
        return None

    try:
        from skills._lib import roadmap_state as rs

        # Pre-check: confirm phase/category exists (matches original inline check)
        state = rs.read_state(state_file)
        if not (
            change_phase in state.get("phases", {})
            and change_category in state["phases"][change_phase].get("categories", {})
        ):
            print(
                f"  ⚠️  roadmap-state.json 中 phase='{change_phase}' "
                f"category='{change_category}' 不存在, 跳过"
            )
            return False

        rs.update_change_count(
            state_file=state_file,
            change_name=name,
            phase=change_phase,
            category=change_category,
            operation="add",
        )
        print("  已更新: .roadmap-state.json")
        return True
    except (KeyError, OSError) as e:
        print(f"⚠️  更新 .roadmap-state.json 失败: {e}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"⚠️  更新 .roadmap-state.json 失败: {e}", file=sys.stderr)
        return False


def update_iteration_proposed(
    project_root: str,
    name: str,
    phase: str,
    category: str,
    priority: str,
    parent_feature: Optional[str] = None,
) -> Optional[bool]:
    """Update iteration.json with status=proposed (propose.md lines 713-760).

    Uses iteration.add_or_update_change (NOT set_deps_info - deps set
    by deps.md Step 6). Graceful skip on ImportError.

    Per Oracle audit: this MUST only call add_or_update_change (not
    set_deps_info) to preserve deps.md Step 6's responsibility boundary.

    When ``parent_feature`` is provided, it is written to iteration.json
    so the change groups under the named feature. The reserved synthetic
    key ``__ungrouped__`` is rejected with ``ValueError`` before any
    state mutation.
    """
    import sys
    if parent_feature == "__ungrouped__":
        raise ValueError(
            "parent_feature='__ungrouped__' is reserved (synthetic feature key); "
            "use a real feature name or omit parent_feature"
        )
    try:
        from skills._lib import iteration as it_mod
    except ImportError as e:
        print(f"⚠️  iteration 模块不可用, 跳过: {e}", file=sys.stderr)
        return None
    try:
        data = it_mod.load(project_root)
        kwargs = {
            "name": name,
            "status": "proposed",
            "phase": phase,
            "category": category,
            "priority": priority,
        }
        if parent_feature is not None:
            kwargs["parent_feature"] = parent_feature
        data = it_mod.add_or_update_change(data, **kwargs)
        it_mod.save(project_root, data)
        print("  已更新: iteration.json (status=proposed)")
        return True
    except (FileNotFoundError,) as e:
        print(f"⚠️  iteration 模块不可用, 跳过: {e}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"⚠️  更新 iteration.json 失败: {e}", file=sys.stderr)
        return False


def _change_dir_exists(project_root: str, name: str) -> bool:
    return os.path.isdir(os.path.join(project_root, "openspec", "changes", name))


def _change_is_archived(project_root: str, name: str) -> bool:
    import glob
    archive_dir = os.path.join(project_root, "openspec", "changes", "archive")
    return any(
        os.path.isdir(p)
        for p in glob.glob(os.path.join(archive_dir, f"*-{name}"))
    )


def batch_create_pending(project_root: str) -> list[str]:
    """Create skeleton changes for all pending suggestions in improvement-approved.md.

    Idempotent: entries whose change already exists under openspec/changes/
    (active) or openspec/changes/archive/ (completed) are skipped, so
    re-running never overwrites existing artifacts.

    Uses the centralized parse_approved_proposals helper which reads BOTH
    the `## 已批准提案` and `## 已实施` sections (the previous inline parser
    only read the region before `## 已实施`, silently missing every entry
    in this repo where everything lives in `## 已实施`).
    """
    from skills._lib.parse_approved import parse_approved_proposals

    approved_file = rddf_paths.approved_file(project_root)
    rows = [(name, "") for name in parse_approved_proposals(approved_file)]
    created = []
    skipped = []
    for name, _ in rows:
        if _change_dir_exists(project_root, name) or _change_is_archived(project_root, name):
            skipped.append(name)
            continue
        try:
            if create_skeleton_change(project_root, name, "default", "general", "P2"):
                created.append(name)
        except Exception as e:
            print(f"WARN: failed to create {name}: {e}", file=sys.stderr)
    if skipped:
        print(f"⏭️  跳过 {len(skipped)} 个已创建/已归档的 change: {', '.join(skipped)}")
    return created


def _collect_existing_features(project_root) -> set:
    """Collect unique parent_feature values from iteration.json, excluding __ungrouped__.

    Single source of truth: only reads .rddf/state/iteration.json (not roadmap-meta.yaml)
    to avoid double-write drift scenarios.

    Returns empty set if iteration.json is missing or has no changes.
    Excludes __ungrouped__ synthetic key (it's a fallback bucket, not user-selectable).
    """
    import json as _json

    iter_path = os.path.join(project_root, ".rddf", "state", "iteration.json")
    if not os.path.isfile(iter_path):
        return set()

    try:
        data = _json.loads(open(iter_path).read())
    except (ValueError, OSError):
        return set()

    features = set()
    for change in data.get("changes", []):
        pf = change.get("parent_feature")
        if pf and pf != "__ungrouped__":
            features.add(pf)
    return features
