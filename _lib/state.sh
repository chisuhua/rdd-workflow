# skills/_lib/state.sh
# Shell helpers for safe JSON/YAML operations via python3.
# Used by propose.md and roadmap.md (and other skills/_lib consumers).
#
# Restored in v2.0.3 (fix-debt-audit-2026-07-14): the prior
# general-harden-doc-consistency change removed these helpers claiming
# "no production callers" — but propose.md and roadmap.md actually
# source this file and call safe_python_json. Restoring the helpers
# preserves the contract that T22 (json.load error handling) introduced.
#
# Contract verified by:
#   - tests/integration/test_json_safety.bats  (safe_python_json)
#   - tests/integration/test_suggestions_format.bats  (read_suggestions / write_suggestions)

# rddf_index_file <project_root> <name>
#   Resolve an index file (improvement-suggestions.md / improvement-approved.md):
#   `.rddf/<name>` when present, else the legacy `<root>/<name>`, else the
#   canonical `.rddf/<name>`. Bash mirror of `_lib/core/rddf_paths.py` (the
#   single source of truth) — keep the precedence identical.
rddf_index_file() {
  local project_root="$1" name="$2"
  if [ -f "$project_root/.rddf/$name" ]; then
    echo "$project_root/.rddf/$name"
  elif [ -f "$project_root/$name" ]; then
    echo "$project_root/$name"
  else
    echo "$project_root/.rddf/$name"
  fi
}

# rddf_improvement_link_prefix <index_file>
#   Markdown link prefix for rows written into <index_file>: `improvements/`
#   for an index inside `.rddf/`, `.rddf/improvements/` for a legacy root-hosted
#   index. Mirror of `rddf_paths.link_prefix`.
rddf_improvement_link_prefix() {
  case "$(dirname "$1")" in
    .rddf|*/.rddf) echo "improvements/" ;;
    *) echo ".rddf/improvements/" ;;
  esac
}

# safe_python_json <json_file> <key>
# Reads a key from a JSON file. Returns "unknown" on any failure
# (missing file, malformed JSON, missing key).
safe_python_json() {
  local file="$1"
  local key="$2"
  python3 -c "
import json, sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    if not isinstance(data, dict):
        print('unknown', end='')
        sys.exit(0)
    parts = sys.argv[2].split('.')
    result = data
    for p in parts:
        if isinstance(result, dict):
            result = result.get(p, None)
            if result is None:
                print('unknown', end='')
                sys.exit(0)
        else:
            print('unknown', end='')
            sys.exit(0)
    print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False), end='')
except (json.JSONDecodeError, OSError, IOError):
    print('unknown', end='')
" "$file" "$key"
}

# safe_python_yaml <yaml_file> <key>
# Reads a key from a YAML file. Returns "unknown" on any failure.
safe_python_yaml() {
  local file="$1"
  local key="$2"
  python3 -c "
import sys
try:
    import yaml
    with open(sys.argv[1]) as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        print('unknown', end='')
        sys.exit(0)
    result = data.get(sys.argv[2], None)
    if result is None:
        print('unknown', end='')
    else:
        print(result if isinstance(result, str) else str(result), end='')
except Exception:
    print('unknown', end='')
" "$file" "$key"
}

# count_pending_suggestions [project_root]
# Counts proposals in .rddf/improvements/ that are NOT in improvement-approved.md.
# Returns 0 if no pending proposals or files are missing.
count_pending_suggestions() {
  local project_root="${1:-.}"
  local imp_dir="$project_root/.rddf/improvements"
  local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"
  
  if [ ! -d "$imp_dir" ]; then
    echo 0
    return
  fi
  
  python3 -c "
import os, re
try:
    imp_dir = '$imp_dir'
    approved_file = '$approved_file'
    
    all_improvements = set()
    for f in os.listdir(imp_dir):
        if f.endswith('.md'):
            all_improvements.add(f[:-3])
    
    approved = set()
    if os.path.isfile(approved_file):
        with open(approved_file) as f:
            approved = set(re.findall(r'\|\s*\[([^\]]+)\]\((?:\.rddf/)?improvements/', f.read()))
    
    print(len(all_improvements - approved))
except Exception:
    print(0)
"
}

# list_improvements <project_root>
# Lists improvement files in .rddf/improvements/ directory.
# Returns newline-separated "name|priority|source|status" entries.
# The status field defaults to "待讨论" if the improvement file has no
# **状态** metadata line (backward compatible with old files).
list_improvements() {
  local project_root="${1:-.}"
  local imp_dir="$project_root/.rddf/improvements"
  if [ ! -d "$imp_dir" ]; then
    echo ""
    return
  fi
  for f in "$imp_dir"/*.md; do
    [ -f "$f" ] || continue
    local name=$(basename "$f" .md)
    # Extract priority and source from frontmatter-like headers
    local priority=$(grep -m1 '^\*\*优先级\*\*:' "$f" 2>/dev/null | sed 's/.*\*\*优先级\*\*: *//' | cut -d'|' -f1 | xargs)
    local source=$(grep -m1 '^\*\*优先级\*\*:' "$f" 2>/dev/null | sed 's/.*| \*\*来源\*\*: *//' | xargs)
    local status=$(grep -m1 '^\*\*状态\*\*:' "$f" 2>/dev/null | sed 's/.*\*\*状态\*\*: *//' | cut -d'|' -f1 | xargs)
    echo "${name}|${priority:-?}|${source:-?}|${status:-待讨论}"
  done
}

# list_approved <project_root>
# Parses improvement-approved.md Markdown table and returns approved entries.
# Returns newline-separated "name|priority|time|approver" entries.
list_approved() {
  local project_root="${1:-.}"
  local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"
  if [ ! -f "$approved_file" ]; then
    echo ""
    return
  fi
  python3 -c "
import sys
with open(sys.argv[1]) as f:
    content = f.read()
# Find the approved table (## 已批准提案 section)
import re
# Match table rows after '## 已批准提案' header
section = re.split(r'## 已批准提案', content)
if len(section) > 1:
    # Find rows: | [name](path) | priority | time | approver |
    rows = re.findall(r'\|\s*\[([^\]]+)\]\([^)]+\)\s*\|\s*(\S+)\s*\|', section[1])
    for name, priority in rows:
        print(f'{name}|{priority}|-|-')
" "$approved_file" 2>/dev/null
}

# append_approved <project_root> <name> <priority>
# Appends a row to the approved proposals table in improvement-approved.md.
append_approved() {
  local project_root="$1"
  local name="$2"
  local priority="$3"
  local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"
  local timestamp=$(date -u +%Y-%m-%d)
  
  if [ ! -f "$approved_file" ]; then
    echo "❌ improvement-approved.md not found" >&2
    return 1
  fi
  
  # Check if already exists
  if grep -q "\[$name\]" "$approved_file" 2>/dev/null; then
    echo "⚠️  $name already in approved list" >&2
    return 0
  fi
  
  # Insert before the ## 已实施 section
  local link_prefix
  link_prefix="$(rddf_improvement_link_prefix "$approved_file")"
  local new_row="| [$name](${link_prefix}$name.md) | $priority | $timestamp | guide-design |"
  
  if grep -q '## 已实施' "$approved_file"; then
    # Insert before ## 已实施
    python3 -c "
import sys
with open(sys.argv[1]) as f:
    lines = f.readlines()
inserted = False
with open(sys.argv[1], 'w') as f:
    for line in lines:
        if not inserted and line.startswith('## 已实施'):
            f.write('$new_row\n\n')
            inserted = True
        f.write(line)
    if not inserted:
        f.write('$new_row\n')
" "$approved_file"
  else
    echo "$new_row" >> "$approved_file"
  fi
  
  sync_suggestions "$project_root" "$name" "approved"
}

# mark_approved_completed <project_root> <name> [completed_date]
# Updates improvement-approved.md: moves entry from "已批准提案" to "已实施" table.
# Optional 3rd arg: the completion date (YYYY-MM-DD). Defaults to today — the
# archive path has no better source, while the terminal-status path knows the
# real completion date from the improvement's own "状态" field.
mark_approved_completed() {
  local project_root="$1"
  local name="$2"
  local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"
  local timestamp="${3:-$(date -u +%Y-%m-%d)}"

  if [ ! -f "$approved_file" ]; then
    return 1
  fi

  APPROVED_FILE="$approved_file" LINK_PREFIX="$(rddf_improvement_link_prefix "$approved_file")" \
  CHANGE_NAME="$name" CHANGE_TS="$timestamp" PROJECT_ROOT="$project_root" \
  python3 << 'PYEOF'
import os, re, sys

approved_file = os.environ["APPROVED_FILE"]
name = os.environ["CHANGE_NAME"]
ts = os.environ["CHANGE_TS"]
project_root = os.environ["PROJECT_ROOT"]

with open(approved_file) as f:
    lines = f.readlines()

completed_section_start = None
for i, line in enumerate(lines):
    if line.startswith('## 已实施'):
        completed_section_start = i
        break

for i, line in enumerate(lines):
    if f'[{name}]' in line and line.strip().startswith('|'):
        if completed_section_start is not None and i > completed_section_start:
            continue

approved_idx = None
approved_line = None
duplicate_count = 0
for i, line in enumerate(lines):
    if f'[{name}]' in line and line.strip().startswith('|'):
        if completed_section_start is not None and i > completed_section_start:
            continue
        if approved_idx is None:
            approved_idx = i
            approved_line = line
        else:
            duplicate_count += 1

if approved_idx is None:
    archive_dir = os.path.join(project_root, 'openspec/changes/archive')
    if os.path.isdir(archive_dir):
        import glob
        pattern = os.path.join(archive_dir, '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-' + name)
        matches = glob.glob(pattern)
        if matches:
            priority = 'P1'
            completed_row = f'| [{name}]({os.environ["LINK_PREFIX"]}{name}.md) | {priority} | {ts} | 已实施 |\n'
            inserted = False
            for i, line in enumerate(lines):
                if line.startswith('## 已实施'):
                    j = i + 1
                    while j < len(lines):
                        if lines[j].strip().startswith('|---'):
                            lines.insert(j + 1, completed_row)
                            inserted = True
                            break
                        j += 1
                    if inserted:
                        break
            if not inserted:
                lines.append(completed_row)
            with open(approved_file, 'w') as f:
                f.writelines(lines)
            sys.exit(0)
    print(f'⚠️ mark_approved_completed: {name} not found in improvement-approved.md and no archive/ detected', file=sys.stderr)
    sys.exit(1)

priority = '?'
if approved_line:
    m = re.search(r'\|\s*\[[^\]]+\]\([^)]+\)\s*\|\s*(\S+)\s*\|', approved_line)
    if m:
        priority = m.group(1)

if approved_idx is not None:
    del lines[approved_idx]

if duplicate_count > 0:
    while True:
        for i, line in enumerate(lines):
            if f'[{name}]' in line and line.strip().startswith('|'):
                if completed_section_start is not None and i > completed_section_start:
                    continue
                del lines[i]
                break
        else:
            break

already_in_completed = False
if completed_section_start is not None:
    for line in lines[completed_section_start + 1:]:
        if f'[{name}]' in line and line.strip().startswith('|'):
            already_in_completed = True
            break

if already_in_completed:
    with open(approved_file, 'w') as f:
        f.writelines(lines)
    sys.exit(0)

completed_row = f'| [{name}]({os.environ["LINK_PREFIX"]}{name}.md) | {priority} | {ts} | 已实施 |\n'
inserted = False
for i, line in enumerate(lines):
    if line.startswith('## 已实施'):
        j = i + 1
        while j < len(lines):
            if lines[j].strip().startswith('|---'):
                lines.insert(j + 1, completed_row)
                inserted = True
                break
            j += 1
        if inserted:
            break

if not inserted:
    lines.append(completed_row)

with open(approved_file, 'w') as f:
    f.writelines(lines)
PYEOF
  local rc=$?
  if [ "$rc" -eq 0 ]; then
    sync_suggestions "$project_root" "$name" "completed"
    return 0
  fi
  return 1
}

# sync_suggestions <project_root> <name> <status>
#   Syncs a change's status between improvement-suggestions.md and improvement-approved.md.
#   - "approved" / "completed": removes the row from suggestions entirely (prevents
#     ghost entries that show as "pending review" when they are already done).
#   - "deferred" / "rejected": updates the status column in place (keeps row visible).
#   - Also accepts optional timestamp: sync_suggestions <root> <name> <status> "<timestamp>"
#   Idempotent: safe to call multiple times.
sync_suggestions() {
  local project_root="$1"
  local name="$2"
  local status="${3:-approved}"
  local timestamp="${4:-$(date -u +%Y-%m-%d)}"
  
  local suggestions_file="$(rddf_index_file "$project_root" improvement-suggestions.md)"
  [ ! -f "$suggestions_file" ] && return 0
  
  REMOVE_ROW=false
  [ "$status" = "approved" ] || [ "$status" = "completed" ] && REMOVE_ROW=true
  
  SUGGESTIONS_FILE="$suggestions_file" CHANGE_NAME="$name" NEW_STATUS="$status" \
  REMOVE_ROW="$REMOVE_ROW" NEW_TIMESTAMP="$timestamp" \
  python3 -c '
import os, re
suggestions_file = os.environ["SUGGESTIONS_FILE"]
name = os.environ["CHANGE_NAME"]
status = os.environ["NEW_STATUS"]
remove_row = os.environ.get("REMOVE_ROW", "false") == "true"
ts = os.environ.get("NEW_TIMESTAMP", "")

with open(suggestions_file) as f:
    lines = f.readlines()

new_lines = []
removed = False
for line in lines:
    if re.search(r"\[" + re.escape(name) + r"\]\((?:\.rddf/)?improvements/", line):
        if remove_row:
            removed = True
            continue  # skip this line entirely
        else:
            parts = line.rstrip("\n").split("|")
            # Format: | [name](path) | priority | source | added_time | status |
            # After split: ["", " [name]...", " priority ", " source ", " date ", " status ", ""]
            if len(parts) >= 6:
                # Timestamped status for deferred/rejected
                status_display = status
                if status in ("deferred", "已延迟"):
                    status_display = f"⏳ 已延迟 ({ts})"
                elif status in ("rejected", "已拒绝"):
                    status_display = f"❌ 已拒绝 ({ts})"
                parts[-2] = f" {status_display} "
                line = "|".join(parts) + "\n"
            removed = True
    new_lines.append(line)

if removed:
    with open(suggestions_file, "w") as f:
        f.writelines(new_lines)
'
}

# register_implemented_proposal <project_root> <name> <priority> <date>
#   Appends a row to the "## 已实施" section of improvement-approved.md.
#   Used for proposals that were implemented but never went through the
#   approval flow (rdd-quick / in-place execution, per ADR-0047) — they
#   have no openspec change, hence no archive dir to match against.
#   Idempotent: a name already present in the file is left untouched.
#   Returns 0 when a row was added, 1 when the name was already registered.
register_implemented_proposal() {
  local project_root="$1"
  local name="$2"
  local priority="${3:-P1}"
  local date="${4:-}"
  local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"

  if [ ! -f "$approved_file" ]; then
    return 1
  fi
  if [ -z "$date" ]; then
    date="$(date -u +%Y-%m-%d)"
  fi

  APPROVED_FILE="$approved_file" LINK_PREFIX="$(rddf_improvement_link_prefix "$approved_file")" \
  CHANGE_NAME="$name" CHANGE_PRI="$priority" CHANGE_DATE="$date" \
  python3 << 'PYEOF'
import os, sys

approved_file = os.environ["APPROVED_FILE"]
name = os.environ["CHANGE_NAME"]
pri = os.environ["CHANGE_PRI"]
date = os.environ["CHANGE_DATE"]

with open(approved_file) as f:
    lines = f.readlines()

for line in lines:
    if f'[{name}]' in line and line.strip().startswith('|'):
        sys.exit(1)   # already registered

row = f'| [{name}]({os.environ["LINK_PREFIX"]}{name}.md) | {pri} | {date} | 已实施 |\n'

# Insert into the first table block of the "## 已实施" section (newest first).
sec = next((i for i, line in enumerate(lines) if line.startswith('## 已实施')), None)
if sec is None:
    print(f'⚠️ register_implemented_proposal: no "## 已实施" section in {approved_file}',
          file=sys.stderr)
    sys.exit(1)

insert_at = None
for i in range(sec + 1, len(lines)):
    if lines[i].startswith('|---'):
        insert_at = i + 1
        break
if insert_at is None:
    insert_at = sec + 1

lines.insert(insert_at, row)
with open(approved_file, 'w') as f:
    f.writelines(lines)
PYEOF
}

# sweep_implemented_proposals <project_root>
# Retires improvement proposals through **two independent paths**:
#
#   1. **archive match** — a row in improvement-approved.md's pending table
#      whose name has a matching `openspec/changes/archive/<date>-<name>/`
#      directory ⇒ moved to the "已实施" section (mark_approved_completed).
#   2. **terminal status** — an improvement file whose front matter `状态`
#      says it is delivered, but which never went through the approval flow
#      and therefore has no archive dir (rdd-quick / in-place execution per
#      ADR-0047) ⇒ moved (if it sits in the pending table) or registered
#      directly in the "已实施" section.
#
# Path 2 exists because path 1 can never fire for those proposals: without
# an openspec change there is no archive directory to match.
#
# A third, **read-only** path reports what neither of the two can fix:
# an archived change whose improvement is not terminal and whose ledger has
# no row at all. The sweep never writes that improvement's `状态` — the
# write side is the P3 archive write-back (or `rddf migrate-improvement-status
# --apply`); the sweep only makes the gap visible
# (`SWEEP_UNREGISTERED_TERMINAL`).
#
# Idempotent: safe to run repeatedly.
sweep_implemented_proposals() {
  local project_root="$1"
  local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"

  if [ ! -f "$approved_file" ]; then
    return 0
  fi

  local archive_dir="$project_root/openspec/changes/archive"

  echo "🔍 扫描已实现提案 (sweep_implemented_proposals)..."
  local moved=0

  # --- Path 1: pending row + matching archive dir ---------------------
  if [ -d "$archive_dir" ]; then
    # Parse pending proposals from improvement-approved.md (before ## 已实施)
    # Extract [name](.rddf/improvements/name.md) entries, check archive dir
    while IFS='|' read -r name rest; do
      [ -z "$name" ] && continue
      # Trim whitespace
      name=$(echo "$name" | xargs)
      # Check for matching archive dir: archive/*-<name>
      if ls -d "$archive_dir/"*-"$name" 2>/dev/null | grep -q .; then
        mark_approved_completed "$project_root" "$name"
        echo "  ✅ $name — 已归档，标记为已实施"
        moved=$((moved + 1))
      fi
    done < <(python3 -c "
import sys, re
with open(sys.argv[1]) as f:
    content = f.read()
# Only scan entries before ## 已实施
section = re.split(r'## 已实施', content)[0]
for m in re.finditer(r'\|\s*\[([^\]]+)\]\((?:\.rddf/)?improvements/([^)]+)\)\s*\|', section):
    print(f\"{m.group(1)}|{m.group(2)}\")
" "$approved_file" 2>/dev/null)
  fi

  # --- Path 2: 状态已标终态、但从未进入 approved 索引的提案 -------------
  local lib_dir
  lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  local registered=0
  while IFS='|' read -r name priority date action; do
    [ -z "$name" ] && continue
    case "$action" in
      move)
        mark_approved_completed "$project_root" "$name" "$date"
        echo "  ✅ $name — 状态已标终态，从已批准移入已实施（${date:-日期未知}）"
        moved=$((moved + 1))
        ;;
      add)
        if register_implemented_proposal "$project_root" "$name" "$priority" "$date"; then
          echo "  ✅ $name — 状态已标终态，登记为已实施（${date:-日期未知}）"
          moved=$((moved + 1))
          registered=$((registered + 1))
        fi
        ;;
    esac
  done < <(
    PROJECT_ROOT="$project_root" APPROVED_FILE="$approved_file" LIB_DIR="$lib_dir" \
    python3 << 'PYEOF' 2>/dev/null
import importlib.util
import os
import re
import sys
from pathlib import Path

root = Path(os.environ["PROJECT_ROOT"])
approved = Path(os.environ["APPROVED_FILE"])
lib_dir = Path(os.environ["LIB_DIR"])

# --- classifier, loaded by file path (no package side effects) ---------
status_mod = lib_dir / "dashboard" / "improvement_status.py"
if not status_mod.is_file():
    sys.exit(0)
spec = importlib.util.spec_from_file_location("_improvement_status", status_mod)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
classify = mod.classify_improvement_status

try:
    import yaml
except ImportError:
    sys.exit(0)

try:
    text = approved.read_text(encoding="utf-8")
except Exception:
    text = ""

ROW_RE = re.compile(r"\|\s*\[([^\]]+)\]\([^)]+\.md\)")
if "## 已实施" in text:
    pending_text, implemented_text = text.split("## 已实施", 1)
else:
    pending_text, implemented_text = text, ""
pending_names = {m.group(1) for m in ROW_RE.finditer(pending_text)}
implemented_names = {m.group(1) for m in ROW_RE.finditer(implemented_text)}

DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
imp_dir = root / ".rddf" / "improvements"
if not imp_dir.is_dir():
    sys.exit(0)

for f in sorted(imp_dir.glob("*.md")):
    try:
        content = f.read_text(encoding="utf-8")
    except Exception:
        continue
    if not content.startswith("---\n"):
        continue
    end = content.find("\n---", 4)
    if end == -1:
        continue
    try:
        meta = yaml.safe_load(content[4:end])
    except Exception:
        continue
    if not isinstance(meta, dict):
        continue
    raw = meta.get("状态") or meta.get("status") or ""
    if not isinstance(raw, str) or not raw.strip():
        continue
    try:
        terminal, label = classify(raw)
    except Exception:
        continue
    # 已作废 = voided, not implemented ⇒ not a retirement.
    if not terminal or label == "已作废":
        continue
    name = f.stem
    if name in implemented_names:
        continue
    action = "move" if name in pending_names else "add"
    priority = meta.get("优先级") or meta.get("priority") or "P1"
    if not isinstance(priority, str) or not priority.strip():
        priority = "P1"
    dates = DATE_RE.findall(raw)
    date = dates[-1] if dates else ""
    print(f"{name}|{priority}|{date}|{action}")
PYEOF
  )

  # --- Path 3: 诊断 —— 已归档但 improvement 非终态、且账本无任何行 ---------
  # 只读：补账器**不得**改写 improvement 的 `状态`
  # （objective-proposal-lifecycle-truth §5 反例 + migrate_improvement_status_cmd.py
  #  的只读安全契约：默认只读、`--apply` 才写）。这里只报一条**可机读**提示，
  # 指向真正的写侧（P3 归档路径的写回步 / `rddf migrate-improvement-status --apply`）。
  while IFS='|' read -r _sweep_imp_name _sweep_change; do
    [ -z "$_sweep_imp_name" ] && continue
    echo "  ⚠  SWEEP_UNREGISTERED_TERMINAL: $_sweep_imp_name — 已归档（change: $_sweep_change）但 状态 非终态且账本无任何行（未写回状态：补账器只读）"
  done < <(
    PROJECT_ROOT="$project_root" APPROVED_FILE="$approved_file" LIB_DIR="$lib_dir" \
    python3 << 'PYEOF' 2>/dev/null
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

root = Path(os.environ["PROJECT_ROOT"])
approved = Path(os.environ["APPROVED_FILE"])
lib_dir = Path(os.environ["LIB_DIR"])

status_mod = lib_dir / "dashboard" / "improvement_status.py"
if not status_mod.is_file():
    sys.exit(0)
spec = importlib.util.spec_from_file_location("_improvement_status", status_mod)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
classify = mod.classify_improvement_status

try:
    import yaml
except ImportError:
    sys.exit(0)

try:
    text = approved.read_text(encoding="utf-8")
except Exception:
    text = ""

ROW_RE = re.compile(r"\|\s*\[([^\]]+)\]\([^)]+\.md\)")
if "## 已实施" in text:
    pending_text, implemented_text = text.split("## 已实施", 1)
else:
    pending_text, implemented_text = text, ""
ledger_names = {m.group(1) for m in ROW_RE.finditer(pending_text)}
ledger_names |= {m.group(1) for m in ROW_RE.finditer(implemented_text)}

archive_dir = root / "openspec" / "changes" / "archive"
if not archive_dir.is_dir():
    sys.exit(0)

imp_dir = root / ".rddf" / "improvements"

for entry in sorted(os.listdir(archive_dir)):
    m = re.match(r"\d{4}-\d{2}-\d{2}-(.+)", entry)
    if not m:
        continue
    change = m.group(1)

    # improvement name: handoff first, change name fallback (same order as
    # _lib/archive.sh's file-presence guard — ADR-0065 Decision 2).
    imp_name = change
    try:
        handoff = json.loads(
            (root / ".rddf" / "state" / "builder" / f"{change}.json").read_text(encoding="utf-8"))
        imp_name = (handoff or {}).get("improvement_name") or change
    except Exception:
        pass

    if imp_name in ledger_names:
        continue

    f = imp_dir / f"{imp_name}.md"
    if not f.is_file():
        continue
    try:
        content = f.read_text(encoding="utf-8")
    except Exception:
        continue
    if not content.startswith("---\n"):
        continue
    end = content.find("\n---", 4)
    if end == -1:
        continue
    try:
        meta = yaml.safe_load(content[4:end])
    except Exception:
        continue
    if not isinstance(meta, dict):
        continue
    raw = meta.get("状态") or meta.get("status") or ""
    if not isinstance(raw, str) or not raw.strip():
        continue
    try:
        terminal, _label = classify(raw)
    except Exception:
        continue
    if terminal:
        continue
    print(f"{imp_name}|{change}")
PYEOF
  )

  if [ "$moved" -gt 0 ]; then
    echo "  🎯 共标记 $moved 个提案为已实施（登记 $registered 个）"
  else
    echo "  无已归档但未标记的提案"
  fi
}

# sweep_stale_suggestions <project_root>
#   Scans improvement-suggestions.md for entries that are already listed in
#   improvement-approved.md (either approved or completed sections) and removes
#   them. Prevents ghost entries where a proposal is already done but the
#   suggestions table still shows "pending review". Idempotent.
sweep_stale_suggestions() {
  local project_root="${1:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  local suggestions_file="$(rddf_index_file "$project_root" improvement-suggestions.md)"
  local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"

  [ ! -f "$suggestions_file" ] && return 0
  [ ! -f "$approved_file" ] && return 0

  PY_SUGGESTIONS="$suggestions_file" PY_APPROVED="$approved_file" python3 -c '
import os, re, sys

suggestions_file = os.environ["PY_SUGGESTIONS"]
approved_file = os.environ["PY_APPROVED"]

with open(approved_file) as f:
    approved_content = f.read()

# Collect all names in improvement-approved.md (both approved and completed sections)
approved_names = set()
for m in re.finditer(r"\[([^\]]+)\]\((?:\.rddf/)?improvements/([^)]+)\)", approved_content):
    approved_names.add(m.group(1))

if not approved_names:
    sys.exit(0)

with open(suggestions_file) as f:
    lines = f.readlines()

new_lines = []
removed = 0
for line in lines:
    # Check if this line contains a suggestion that is now in approved
    m = re.search(r"\[([^\]]+)\]\((?:\.rddf/)?improvements/", line)
    if m and m.group(1) in approved_names:
        removed += 1
        continue
    new_lines.append(line)

if removed > 0:
    # Preserve empty table structure: if only header+separator remain, keep them
    with open(suggestions_file, "w") as f:
        f.writelines(new_lines)
    print(f"🧹 sweep_stale_suggestions: removed {removed} stale entries from suggestions table")
' 2>/dev/null || true
}

# check_dirty_key_files [project_root]
#   Detects uncommitted (unstaged) changes to improvement-suggestions.md and
#   improvement-approved.md via `git diff --name-only`. Emits a warning block
#   listing the dirty files and a recovery hint when any are dirty.
#   Non-blocking: always returns 0.
#   Used by guide/scan-state.sh before destructive git operations.
check_dirty_key_files() {
  local project_root="${1:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  local dirty_files=""

  for f in "improvement-suggestions.md" "improvement-approved.md"; do
    local path rel
    path="$(rddf_index_file "$project_root" "$f")"
    rel="${path#"$project_root"/}"
    if git -C "$project_root" diff --name-only -- "$rel" 2>/dev/null | grep -qx -- "$rel"; then
      dirty_files="$dirty_files $rel"
    fi
  done

  if [ -n "$dirty_files" ]; then
    echo "⚠️  关键文件有未提交更改:$dirty_files"
    echo "   建议: git add$dirty_files && git commit -m 'save key workflow files'"
    echo "   避免 git checkout -- . 回滚丢失数据"
  fi
  return 0
}

# detect_approved_inconsistency <project_root>
# Detect suggestions marked "completed" in improvement-suggestions.md that have
# no corresponding entry in improvement-approved.md. Outputs a warning if
# inconsistent. Non-blocking: always returns 0.
# Uses env-var passing (PY_SUGGESTIONS / PY_APPROVED) per Oracle C1 fix to
# avoid bash string-interpolation injection.
detect_approved_inconsistency() {
    local project_root="${1:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
    local suggestions_file="$(rddf_index_file "$project_root" improvement-suggestions.md)"
    local approved_file="$(rddf_index_file "$project_root" improvement-approved.md)"

    [ ! -f "$suggestions_file" ] && return 0

    PY_SUGGESTIONS="$suggestions_file" PY_APPROVED="$approved_file" python3 -c '
import os, re, sys

suggestions_file = os.environ["PY_SUGGESTIONS"]
approved_file = os.environ["PY_APPROVED"]

try:
    with open(suggestions_file) as f:
        suggestions = f.read()

    sug_entries = set()
    for m in re.finditer(r"\|\s*\[([^\]]+)\]\((?:\.rddf/)?improvements/[^)]+\)\s*\|\s*\S+\s*\|\s*\S+\s*\|\s*(\S+)", suggestions):
        name = m.group(1).strip()
        status = m.group(2).strip()
        if status in ("completed", "已完成"):
            sug_entries.add(name)

    if not sug_entries:
        sys.exit(0)

    approved_names = set()
    if os.path.isfile(approved_file):
        with open(approved_file) as f:
            content = f.read()
        approved_names = set(re.findall(r"\|\s*\[([^\]]+)\]\((?:\.rddf/)?improvements/", content))

    missing = sug_entries - approved_names
    if missing:
        names_str = ", ".join(sorted(missing))
        print(f"⚠️  {len(missing)} 个 suggestions 标记已完成但无 approved 记录: {names_str}")
        print("   建议审计: 检查这些 change 是否已归档，或通过 guide-arch 补充批准")
except Exception:
    pass
' 2>/dev/null
}