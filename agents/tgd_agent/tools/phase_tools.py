"""
tGD-Agent 7-phase product pipeline tools.

Each tool produces an artifact markdown file under PROJECTS_DIR/<project>/<phase>.md
following tGD's "evidence-driven" mandate — every artifact has Sign-off section.
"""
import os
import json
from pathlib import Path
from datetime import datetime

PROJECTS_DIR = Path(__file__).resolve().parent.parent.parent / "projects"
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

PHASE_ARTIFACTS = {
    "map": "MAP.md",
    "define": "PRD.md",
    "plan": "TASKS.md",
    "develop": "DEVLOG.md",
    "verify": "TEST-REPORT.md",
    "review": "REVIEW.md",
    "ship": "RELEASE.md",
}


def _project_dir(project_name: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in project_name.lower())
    p = PROJECTS_DIR / safe
    p.mkdir(parents=True, exist_ok=True)
    return p


def _write_artifact(project_name: str, phase: str, title: str, body: str, signoffs: list) -> str:
    """Write a phase artifact with frontmatter and sign-off block."""
    fname = PHASE_ARTIFACTS[phase]
    fpath = _project_dir(project_name) / fname
    ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    frontmatter = f"""---
project: {project_name}
phase: {phase.upper()}
artifact: {fname}
created: {ts}
status: in-progress
---

# {title}

{body}

---

## Sign-off

"""
    for role, status in signoffs:
        emoji = "✅" if status == "approved" else "⏳"
        frontmatter += f"- [{emoji if status == 'approved' else ' '}] **{role}**: {status.title()}\n"

    fpath.write_text(frontmatter, encoding="utf-8")
    return str(fpath.relative_to(PROJECTS_DIR.parent))


def _read_artifact(project_name: str, phase: str) -> str:
    fpath = _project_dir(project_name) / PHASE_ARTIFACTS[phase]
    if fpath.exists():
        return fpath.read_text(encoding="utf-8")
    return f"_No {PHASE_ARTIFACTS[phase]} yet._"


# ── Tool 1: MAP ──────────────────────────────────────────────────
def map_phase(project_name: str, codebase_summary: str, tech_stack: str) -> dict:
    """MAP phase: scan and map the existing codebase. Produces MAP.md.
    
    Args:
        project_name: kebab-case project id
        codebase_summary: high-level overview of existing code
        tech_stack: comma-separated list of languages/frameworks
    """
    body = f"""## Codebase Overview

{codebase_summary}

## Tech Stack

{tech_stack}

## Entry Points

- _To be filled during MAP interview_

## Open Questions

1. _Boundary of scope?_
2. _External dependencies?_
3. _Test coverage baseline?_
"""
    path = _write_artifact(
        project_name, "map", f"MAP: {project_name}",
        body, [("PM", "pending"), ("DEV", "pending")]
    )
    return {"phase": "MAP", "artifact": path, "status": "in-progress"}


# ── Tool 2: DEFINE ───────────────────────────────────────────────
def define_phase(project_name: str, target_users: str, success_metric: str, scope_in: str, scope_out: str) -> dict:
    """DEFINE phase: produce PRD.md with users, success metrics, scope.
    
    Args:
        project_name: kebab-case project id
        target_users: who will use this product
        success_metric: how success is measured
        scope_in: bullet list of what's in scope
        scope_out: bullet list of what's out of scope
    """
    body = f"""## Target Users

{target_users}

## Success Metric

{success_metric}

## Scope (In)

{scope_in}

## Scope (Out)

{scope_out}

## User Stories

- _As a <user>, I want <action>, so that <value>_ — _to be elaborated_
"""
    path = _write_artifact(
        project_name, "define", f"PRD: {project_name}",
        body, [("PM", "pending")]
    )
    return {"phase": "DEFINE", "artifact": path, "status": "awaiting-PM-signoff"}


# ── Tool 3: PLAN ─────────────────────────────────────────────────
def plan_phase(project_name: str, tasks: str) -> dict:
    """PLAN phase: break work into verifiable tasks. Produces TASKS.md.
    
    Args:
        project_name: kebab-case project id
        tasks: JSON array of {"id": "T1", "title": "...", "verify": "..."}
    """
    try:
        task_list = json.loads(tasks) if tasks.strip().startswith("[") else [{"id": f"T{i+1}", "title": line.strip("- "), "verify": "manual review"} for i, line in enumerate(tasks.splitlines()) if line.strip()]
    except json.JSONDecodeError:
        task_list = [{"id": f"T{i+1}", "title": line.strip("- "), "verify": "manual review"} for i, line in enumerate(tasks.splitlines()) if line.strip()]

    body = "## Tasks\n\n"
    for t in task_list:
        body += f"### {t.get('id', '?')}: {t.get('title', 'Untitled')}\n\n"
        body += f"- **Verify**: {t.get('verify', 'TBD')}\n\n"

    path = _write_artifact(
        project_name, "plan", f"TASKS: {project_name}",
        body, [("DEV", "pending")]
    )
    return {"phase": "PLAN", "artifact": path, "task_count": len(task_list), "status": "awaiting-DEV-signoff"}


# ── Tool 4: DEVELOP ──────────────────────────────────────────────
def develop_phase(project_name: str, files_changed: str, dev_notes: str) -> dict:
    """DEVELOP phase: log code changes. Produces DEVLOG.md.
    
    Args:
        project_name: kebab-case project id
        files_changed: bullet list of file paths modified
        dev_notes: implementation notes, decisions, blockers
    """
    body = f"""## Files Changed

{files_changed}

## Implementation Notes

{dev_notes}

## Test Status

- _Run: `pytest` or `npm test` and record results below_

```
_Insert test output here_
```
"""
    path = _write_artifact(
        project_name, "develop", f"DEVLOG: {project_name}",
        body, [("DEV", "pending")]
    )
    return {"phase": "DEVELOP", "artifact": path, "status": "in-progress"}


# ── Tool 5: VERIFY ───────────────────────────────────────────────
def verify_phase(project_name: str, test_command: str, test_output: str, pass_count: int, fail_count: int) -> dict:
    """VERIFY phase: run tests, produce TEST-REPORT.md.
    
    Args:
        project_name: kebab-case project id
        test_command: exact command run (e.g. "pytest -v")
        test_output: full test output (or last 50 lines)
        pass_count: number of tests passed
        fail_count: number of tests failed
    """
    verdict = "✅ PASS" if fail_count == 0 and pass_count > 0 else "❌ FAIL"
    body = f"""## Test Command

```
{test_command}
```

## Result

{verdict} — **{pass_count} passed / {fail_count} failed**

## Output (excerpt)

```
{test_output}
```

## Evidence-Driven Mandate

> "If a test wasn't run, it didn't pass." — Every assertion below must reference
> a real command exit code, not a claim.
"""
    path = _write_artifact(
        project_name, "verify", f"TEST-REPORT: {project_name}",
        body, [("QA", "pending")]
    )
    return {
        "phase": "VERIFY", "artifact": path,
        "verdict": verdict, "pass": pass_count, "fail": fail_count,
        "status": "awaiting-QA-signoff"
    }


# ── Tool 6: REVIEW ───────────────────────────────────────────────
def review_phase(project_name: str, findings: str, suggestions: str) -> dict:
    """REVIEW phase: code quality review. Produces REVIEW.md.
    
    Args:
        project_name: kebab-case project id
        findings: list of issues found (each with file:line)
        suggestions: concrete fix suggestions paired with findings
    """
    body = f"""## Findings

{findings}

## Suggestions

{suggestions}

## Verdict

- [ ] Approved — proceed to SHIP
- [ ] Changes requested — back to DEVELOP
"""
    path = _write_artifact(
        project_name, "review", f"REVIEW: {project_name}",
        body, [("QA", "pending"), ("DEV", "pending")]
    )
    return {"phase": "REVIEW", "artifact": path, "status": "awaiting-QA+DEV-signoff"}


# ── Tool 7: SHIP ─────────────────────────────────────────────────
def ship_phase(project_name: str, version: str, release_notes: str) -> dict:
    """SHIP phase: final sign-off gate. Produces RELEASE.md.
    
    Args:
        project_name: kebab-case project id
        version: semver tag (e.g. "v0.1.0")
        release_notes: what changed, who to ping, rollback plan
    """
    body = f"""## Version

`{version}`

## Release Notes

{release_notes}

## Sign-off Gate

- [ ] **PM**: All PRD acceptance criteria met
- [ ] **QA**: TEST-REPORT shows green
- [ ] **DEV**: REVIEW sign-offs complete
- [ ] **PM**: Final ship approval

## Rollback Plan

_To be filled before tagging_
"""
    path = _write_artifact(
        project_name, "ship", f"RELEASE: {project_name} {version}",
        body, [("PM", "pending")]
    )
    return {"phase": "SHIP", "artifact": path, "version": version, "status": "awaiting-PM-final-signoff"}


# ── Status / Read tools ──────────────────────────────────────────
def tgd_status(project_name: str) -> dict:
    """Check the current phase status of a project."""
    pd = _project_dir(project_name)
    state = {"project": project_name, "phases": {}}
    for phase, fname in PHASE_ARTIFACTS.items():
        fpath = pd / fname
        state["phases"][phase.upper()] = {
            "exists": fpath.exists(),
            "modified": datetime.fromtimestamp(fpath.stat().st_mtime).strftime("%Y-%m-%d %H:%M") if fpath.exists() else None,
        }
    return state


def list_projects() -> dict:
    """List all tGD projects and their progress."""
    projects = []
    for p in sorted(PROJECTS_DIR.iterdir()):
        if not p.is_dir():
            continue
        done = sum(1 for fname in PHASE_ARTIFACTS.values() if (p / fname).exists())
        projects.append({"name": p.name, "phases_complete": f"{done}/7"})
    return {"projects": projects, "count": len(projects)}


# ── Progress Display ─────────────────────────────────────────────
PROGRESS_PHASES = ["MAP", "DEFINE", "PLAN", "DEVELOP", "VERIFY", "REVIEW", "SHIP"]
PROGRESS_EMOJI = {
    "MAP": "🗺️", "DEFINE": "📋", "PLAN": "🧩",
    "DEVELOP": "🛠️", "VERIFY": "✅", "REVIEW": "🔍", "SHIP": "🚀"
}


def progress_bar(current_phase: str) -> str:
    """Return a markdown progress bar showing current phase."""
    if current_phase not in PROGRESS_PHASES:
        current_phase = "MAP"
    idx = PROGRESS_PHASES.index(current_phase)
    parts = []
    for i, p in enumerate(PROGRESS_PHASES):
        if i < idx:
            parts.append(f"✅ {PROGRESS_EMOJI[p]} {p}")
        elif i == idx:
            parts.append(f"**▶️ {PROGRESS_EMOJI[p]} {p}**")
        else:
            parts.append(f"⬜ {p}")
    return " → ".join(parts)
