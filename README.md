# Project Setup Kit

Install it into an empty repo. It takes you from "I have an idea" to a repo with a design contract, a linted backlog, and its own build agents. Then it gets out of the way — the harness it generates belongs to the project, not to this kit.

```
/project-setup-kit:setup-project
```

That's it. It runs the chain and asks you things.

---

## What it does

| Step | Skill | Produces |
|---|---|---|
| 1 | `project-brief` | `PRD.md` — the daily loop, non-goals, constraints, **the build tier** |
| 2 | `stack-decide` | `STACK.md` — locked stack (ADRs), the check command, **the gate manifest** |
| 3 | `design-author` | `DESIGN.md` — fixed §1–§12, literal DDL and contracts, locked ADRs, **the register of what's not specified** |
| 4 | `scaffold` | The repo — dirs, CI, containers, and a check command that's green from cold and red when broken |
| 5 | `harness-forge` | `CLAUDE.md` + `.claude/skills/**` + hooks, **generated for this stack** by `scripts/forge.sh` from the values the skill writes; then `scripts/verify.py` checks the generated files |
| 6 | `backlog-author` | `PLAN.md` — epics, stories, deps, **testable** acceptance criteria |
| 7 | `plan-lint` | Audits the plan: dep cycles, untestable AC, uncovered design sections |
| 8 | seed + `harness-doctor` | Seeds the harness's first story, then audits the assembled repo: tool grants, artifact ownership, dispatch paths, return contracts |

---

## The four ideas it's built on

**A design doc is a contract, not documentation.** Every later agent cites it. So it has a fixed section map (§1–§12), literal DDL and literal API contracts rather than prose, and locked ADRs that record what was *rejected* — because a decision that keeps getting re-argued isn't locked.

**"I don't know yet" needs a legitimate home.** Asked for a schema it lacks the information to specify, a model will produce a plausible one — and it will look exactly as confident as the parts it actually knows. Nobody can tell later. So `DESIGN.md` §11 is a register of what is deliberately unspecified, each entry marked **BLOCKING** or **DEFERRABLE**. `backlog-author` **refuses to run** while anything is BLOCKING. Otherwise the honest gap gets laundered into a confident requirement one step downstream, and an engineer builds it while a reviewer passes it.

**A gate that can't run is worse than no gate.** It lies about what's being checked, and you believe it. So `stack-decide` emits a manifest of the gates the stack actually supports, and `harness-forge` emits *only* those. No ORM, no migration gate. No design tokens, no token lint.

**Shared vocabulary, not just shared section numbers.** Three agents can cite the same section and still call the same concept three different names — the scoper writes "account," the engineer builds `User`, the reviewer reads "member," and grep stops finding things. So `DESIGN.md` §2.1 is a glossary: one canonical term per concept, the rejected synonyms listed under `Avoid`, and a `Code:` anchor tying each term to its table or type. The scoper writes briefs in it, and the reviewer flags code that names a concept by an avoided word.

---

## Parallelism is the default, not the reward

The generated harness dispatches **up to 3 units concurrently**. Serial is what a *specific* unit falls back to, not the posture of the build.

Two units run together when four things hold: **no dependency edge · disjoint owned file trees · at most one migration-authoring unit in flight · concurrent test suites can't see each other.** The trees are declared per unit in `PLAN.md`'s dispatch-unit table, so disjointness is decided at planning time, not discovered mid-build. Fail a condition and that unit waits while the rest keep going.

**One writer per unit.** A lone unit runs synchronously when supported. Parallel units get separate git worktrees. The orchestrator waits for reports before checking the combined build. A worker can be running tests without changing files. If its status is unknown, preserve its checkout and pause the join. Resume or replace it only after confirming it stopped.

**None of this is configured, it's derived.** `stack-decide` requires a test-isolation decision, `scaffold` builds it as a hard gate, and `harness-forge` emits the concurrency the result actually supports — the same way it emits only the gates the stack can run. If isolation is missing, the harness says so *in a sentence that calls itself a defect*, because a build that quietly serializes is one nobody ever fixes: the cost is invisible and permanent, and each session assumes the last one had a reason.

---

## Proportionality

Choose by verification and coordination needs. A six-story payment system may need independent review. A thirty-story collection of isolated formatting changes can stay with one builder.

| Tier | Choose when | Harness |
|---|---|---|
| **small** | One builder can verify the work with executable checks. | One build loop. No gates, no subagents. |
| **orchestrated** | Independent review, specialized gates or coordinated work across separate components is required. | One orchestrator that reads the whole design contract and dispatches epic-sized units — walking skeleton first, full gates and composite review at join points, stack gates where the manifest says so. |

Why not per-story dispatch? Measured head-to-head on the same product, a per-story harness
(3–7 subagent dispatches per story, full suite per story) finished 8 of 62 stories in the time an
epic-unit orchestration finished the whole build — and story-granular acceptance criteria can all
pass while the assembled product misses its point. `KIT_DESIGN.md` KD-019 and `HARNESS-REDESIGN.md`
carry the full argument.

---

## Why `harness-doctor` is mandatory

The setup verifier checks the tier, gate selection, generated skills and hook wiring before planning. The final reviewer checks the assembled project for contradictions the script cannot detect. A skill can demand a tool its agent was never granted, write a file nobody reads, or contradict `CLAUDE.md` outright — and it all looks fine until the build quietly stops verifying itself.

Hand-written harnesses routinely carry several load-bearing contradictions. Generated ones start worse. So setup does not complete with an open BLOCKER.

It also audits the enforcement layer: the hooks, the git pre-commit hook and the permission rules the harness ships with, including that none of them runs tests.

---

## When an agent has a question, it can reach you

Both halves of the system — the setup chain and the harness it generates — stop at gates by design. `design-author` refuses to invent a schema nobody specified. A story goes `blocked` rather than guessing at a reserved decision. That is the whole point.

But a stopped build looks exactly like a finished one from outside, and the difference gets noticed late. **The way a silent stop actually ends is a human coming back hours later and telling an agent to carry on — past the gate that fired correctly.** So every gate that waits on a person pushes the question to your phone, via Pushover.

### Setup

One step — the two Pushover keys:

```bash
cp scripts/pushover.env.example ~/.claude/pushover.env   # fill in the two keys
chmod 600 ~/.claude/pushover.env
scripts/notify.sh selftest                                # a push should arrive
```

They live in `~/.claude/`, outside every repo — one copy serves the kit and every project it generates, and no `git add` can reach them.

**The hook ships with the plugin** (`hooks/hooks.json`), so there is nothing to paste into `settings.json` and nothing to keep up to date. It pushes **only when Claude has a question or is waiting for your input**, at silent priority — permission prompts and every other notification are dropped (they fire constantly in supervised sessions, across every project on the machine), and repeats within 5 minutes are deduped per project.

A second hook keeps `~/.claude/scripts/notify.sh` in step with the installed plugin on every session start. That path exists because `${CLAUDE_PLUGIN_ROOT}` is set for hooks and commands but **not** for a skill's or subagent's Bash, so the skills call a stable path, and the sync hook is what stops it drifting a version behind. The same hook writes the plugin's location to `~/.claude/project-setup-kit.root`, so a skill finds the kit's own files with one `cat` instead of searching the disk. Both copies update together; neither is yours to maintain.

Generated projects get their own `.claude/scripts/notify.sh` for the loud channel, and **deliberately no hook** — a per-project hook would fire on top of the plugin's, and a channel that buzzes twice for nothing gets muted before the one time it mattered.

### The Ask Contract

A push that says *"I have a question about §4.2"* is useless from a lock screen. You are not looking at §4.2. You may never have read it.

So `ASK_CONTRACT.md` fixes what a question must contain, and `notify.sh ask` **refuses to send** without it: **what's actually stuck** in the words a non-engineer would use · **at least two options, each with what picking it means in practice** · **what the agent would pick, why, and what would change its mind** · **what stays blocked** until you answer. No jargon you haven't used first.

**And one push per stop, never one per question.** A stop that carries several questions sends a single summary push (`--count N`) — the numbered one-liners on your phone, the full options and recommendations at the terminal and in `OPEN_QUESTIONS.md`. A phone that buzzes five times for one stop gets muted.

Not a style preference. A question that can't be answered in four seconds gets no answer, or gets *"you decide"* — which is a decision you were never actually shown, recorded downstream as **locked** when it was really just abandoned. Same contract governs terminal questions, so the two channels can't drift.

**Delivery never fails a build.** `notify.sh` exits 0 whether or not the message arrived; a notification that can halt a run stops it for a reason unrelated to the code. `selftest` is the one mode that fails loudly, and `harness-doctor` check 12 verifies the wiring is real rather than assuming it.

---

## Testing the generator

Run `python3 -B tests/test_forge.py -v` from the kit root with Git, Bash and Python 3.
The suite generates disposable projects for both tiers, exercises the write and commit
hooks, and checks rejection of invalid inputs. It checks the text of recovery instructions.
To check a generated project during setup, run `python3 -I scripts/verify.py /path/to/project` from the kit root. Add `--final` after seeding the plan. This requires the local HARNESS_VALUES.json and the v0.8 STACK.md table. Existing projects keep their current harness.

The suite verifies generated instructions offline. Measuring actual agent behavior requires a live Claude Code build.

## Design notes

`KIT_DESIGN.md` holds the locked decisions (KD-001…023) and the rationale. Read it before changing anything here.
