"""Check a freshly generated project without executing any project commands."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

GATES = {p.parent.name for p in (Path(__file__).resolve().parents[1] / "templates/gates").glob("*/SKILL.md.tmpl")}
CORE = {"small": {"build-loop"}, "orchestrated": {"orchestrate-build", "join-review"}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def manifest(text, tier):
    # Read the selected column from STACK independently of the forge inputs.
    parts = re.split(r"(?im)^##\s+Gate manifest\b[^\n]*", text)
    require(len(parts) == 2, "STACK.md needs exactly one Gate manifest")
    section = re.split(r"(?m)^## ", parts[1])[0]
    clean = section.replace("*", "").replace(chr(96), "").lower()
    require(re.findall(r"(?m)^tier:[ \t]*(\w+)[ \t]*$", clean) == [tier],
            "STACK.md tier disagrees with PRD.md or is missing")
    rows = [[c.strip() for c in line.strip().strip("|").split("|")]
            for line in clean.splitlines() if line.strip().startswith("|")]
    require(rows and rows[0][:3] == ["gate", "small", "orchestrated"],
            "expected Gate | small | orchestrated columns in STACK.md")
    selected, seen = set(), set()
    for row in rows[1:]:
        if re.fullmatch(r":?-+:?", row[0]):
            continue
        name = row[0]
        require(len(row) >= 3 and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name)
                and name not in seen and row[1] == "no" and row[2] in ("yes", "no"),
                f"invalid or duplicate gate row in STACK.md: {name}")
        seen.add(name)
        if tier == "orchestrated" and row[2] == "yes":
            selected.add(name)
    require(GATES <= seen, f"STACK.md missing gates: {sorted(GATES - seen)}")
    return selected, seen


def verify(root, final):
    def read(rel, executable=False):
        path = root / rel
        require(root in path.resolve().parents and path.is_file(), f"missing or external: {rel}")
        text = path.read_text(encoding="utf-8")
        require(text.strip(), f"empty file: {rel}")
        if executable:
            require(path.stat().st_mode & 0o100, f"not executable: {rel}")
            shell = "bash" if "bash" in text.splitlines()[0] else "sh"
            # Syntax only, with a clean environment to avoid shell startup scripts.
            result = subprocess.run([shell, "-n"], input=text, text=True, env={"PATH": "/usr/bin:/bin"})
            require(result.returncode == 0, f"shell syntax error: {rel}")
        return text

    tiers = re.findall(r"(?m)^<!--[ \t]*TIER: (small|orchestrated) -->[ \t]*$", read("PRD.md"))
    require(len(tiers) == 1, "expected one PRD.md tier marker")
    tier = tiers[0]
    selected, known = manifest(read("STACK.md"), tier)
    values = json.loads(read("HARNESS_VALUES.json"))
    require(set(values.get("gates", [])) == selected & GATES, "gate selection disagrees with STACK.md")
    state = values["STATE_FILE"]
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*[.]md", state), "invalid state filename")
    for name in ("CLAUDE.md", state):
        content = read(name)
        require("Harness tier: " + tier.upper() + "." in content, f"wrong tier in {name}")
        require("{{" not in content, f"unresolved placeholder in {name}")

    skills = root / ".claude/skills"
    expected = CORE[tier] | selected
    actual = {p.parent.name for p in skills.glob("*/SKILL.md")}
    stale = ((known | CORE["small"] | CORE["orchestrated"]) & actual) - expected
    require(not stale, f"unexpected skills: {sorted(stale)}")
    for name in sorted(expected):
        body = read(f".claude/skills/{name}/SKILL.md")
        require("{{" not in body, f"unresolved placeholder in {name}")
        require(re.search(r"(?m)^name:\s*" + re.escape(name) + r"\s*$", body), f"wrong skill name: {name}")

    settings = json.loads(read(".claude/settings.json"))
    required = [("PreToolUse", "Bash", "guard-bash"), ("PreToolUse", "Edit|MultiEdit|Write|NotebookEdit", "guard-writes")]
    if values.get("FORMAT_COMMAND", "").strip():
        required.append(("PostToolUse", "Edit|MultiEdit|Write", "format"))
    for event, matcher, name in required:
        rel = f".claude/hooks/{name}.sh"
        command = '"$CLAUDE_PROJECT_DIR"/' + rel
        require(any(hook.get("type") == "command" and hook.get("command") == command
                    and (event != "PreToolUse" or hook.get("onFailure") == "block")
                    for entry in settings["hooks"].get(event, []) if entry.get("matcher") == matcher
                    for hook in entry["hooks"]), f"missing or miswired hook: {name}")
        require("{{" not in read(rel, True), f"unresolved placeholder in {rel}")
    read(".claude/scripts/notify.sh", True)
    read(".claude/ASK_CONTRACT.md")
    require("{{" not in read(".githooks/pre-commit", True), "unresolved pre-commit placeholder")
    if final:
        plan = read(values["PLAN"])
        next_action = re.search(r"(?ms)^## NEXT ACTION[ \t]*\n(.*?)(?=^## |^---|\Z)", read(state))
        require(next_action, "missing NEXT ACTION")
        action = next_action.group(1)
        if tier == "orchestrated":
            units = re.search(r"(?ms)^## Dispatch units[ \t]*\n(.*?)(?=^## |\Z)", plan)
            require(units, "PLAN.md missing Dispatch units")
            require(re.search(r"(?m)^\|[ \t]*U0[ \t]*\|", units.group(1)) and
                    re.search(r"\bU0\b", action), "seed U0 in plan and NEXT ACTION")
        else:
            story = re.search(r"\bS-\d+\.\d+\b", action)
            require(story and re.search(r"(?m)^###[ \t]+" + re.escape(story.group()) + r"\b", plan),
                    "seed NEXT ACTION with a planned story ID")
    print(f"Verified {tier} structure, {len(expected)} skills and {len(required)} tool hooks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--final", action="store_true", help="also require plan and progress sections")
    args = parser.parse_args()
    try:
        verify(args.project.resolve(), args.final)
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
        sys.exit(f"verify: {exc}")
