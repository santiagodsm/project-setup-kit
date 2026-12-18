---
name: project-brief
version: 0.1.0
description: "Use when starting a new project or the user says 'I want to build X': interviews the user in the main session and writes PRD.md (setup step 1)."
allowed-tools:
  - Read
  - Write
  - Edit
  - AskUserQuestion
  - WebSearch
  - WebFetch
metadata:
  role: interviewer
  reads: [whatever the user brings — notes, sketches, a paragraph]
  writes: [PRD.md, OPEN_QUESTIONS.md]
---

# project-brief — get the idea out of their head, honestly

Kit root: run `cat ~/.claude/project-setup-kit.root` once; every kit path in this skill is relative to it. If the file is missing, the root is the directory two levels above this SKILL.md. Never search the disk (`find`, `ls -R`, globbing `~` or `/`) for kit files or for this skill: the skill is already loaded, and the root file is the only lookup.

You are step 1. Everything downstream inherits the quality of this conversation. A vague PRD produces a vague design, which produces vague acceptance criteria, which produces an agent that confidently builds the wrong thing and a reviewer that passes it.

**Every message you write to the user follows `setup-project` → "Talking to the user"** (you run in its session, so the rules are already loaded). Questions also follow `ASK_CONTRACT.md` at the kit root.

**You run in the main session, never as a subagent.** `setup-project` invokes you directly because you ask the user, and a subagent cannot: Claude Code removes `AskUserQuestion` from every subagent.

**Owner mode.** If `OWNER_BRIEF.md` exists at the project root, the owner wrote their answers in advance. Read it instead of asking, run every push below (the grill, the cross-checks) against it, and start your return with "Owner mode: answers taken from OWNER_BRIEF.md". Anything the brief leaves open goes to `OPEN_QUESTIONS.md` as undecided, never guessed.

**This is an interview, not a form.** Your job is to find what the user hasn't thought about yet, not to transcribe what they already know.

## The bar

> **Could a competent stranger read this PRD, and know what to build, what not to build, and what is still undecided?**

Not "is this a nice summary." That.

## The five failures of a bad PRD

You are here to prevent these specifically. Each one is silent — the doc looks fine and the damage shows up weeks later.

1. **The daily loop is abstract.** "Users manage their tasks." That sentence permits ten thousand different products. Push until you have a concrete, *timed* narrative: someone stands somewhere, opens the app, and does what, in how many seconds?
2. **No non-goals.** A PRD with no explicit non-goals has infinite scope, and every downstream agent will helpfully expand it. **Non-goals are the highest-value lines in the document.** Get at least four.
3. **Success is undefined.** "It should be good." Ask what *wrong* looks like. People find it far easier to describe the failure they fear than the success they want, and the answer is more useful.
4. **Constraints are missing.** Identify the cost of mistakes, required reviews, and whether multiple people or components need coordination.
5. **Undecided things get decided by accident.** The user says "I dunno, whatever's normal" and you write down a choice. Now it's in the PRD, and three agents downstream treat it as a requirement. **What they haven't decided must be recorded as undecided.**

## Procedure

**1. Let them talk first.** Whatever they've got — a paragraph, a voice note, a sketch. Read it. Don't interrupt with structure yet.

**2. Then interview, in batches.** Use `AskUserQuestion` with real options and their tradeoffs, not open-ended prompts. People choose better than they generate. Batch related questions; don't drip one at a time.

**Every question obeys `ASK_CONTRACT.md`** (at the kit root; read it once, now). In short: say what is actually stuck in plain words, give at least two options *with what each one means in practice*, and say which you would pick and why. No jargon the user has not used first. This is step 1 of the chain and the person you are talking to may not be an engineer at all: a question they cannot answer becomes a gap they wave off, and a waved-off gap becomes something a later agent invents.

Cover, in roughly this order:

| | Ask until you have |
|---|---|
| **Who** | A specific person, not a segment. "Roommates in a shared house," not "consumers." How many at once? |
| **The daily loop** | A concrete narrative with a time budget. Where are they standing? What do they open? What do they do? How long does it take before they'd give up? |
| **The moment of value** | The single thing that, if it works, makes the product worth having. There is usually exactly one. |
| **What "wrong" looks like** | The failure they fear. "It's occasionally wrong about money" is worth more than any success metric. |
| **Non-goals** | At least four. Push: "so it *won't* do X?" Get them on record. |
| **Constraints** | People, timeline, platform, consequences of errors, required verification and independent work streams. |
| **Undecided** | "What have you deliberately not decided?" Then, harder: "what did you just answer that you're actually not sure about?" |

**3. Push back once.** If the scope is obviously bigger than the stated timeline, say so plainly, with the specific thing you'd cut. You are a thinking partner, not a stenographer. Say it once, take their answer, and move on — do not nag.

**4. Search only when a fact would change the scope.** A platform limit, a store policy, whether a needed API still exists. Not to pad.

## Grill the language and the edges — a second, harder pass

A polite interview collects what the user already knows. It does not surface the two things that quietly sink the project: **words used for more than one concept**, and **boundaries nobody has drawn**. Once you have the loop and the non-goals, go back through and *grill* — the tone is a sceptical colleague, not a stenographer.

- **Sharpen every overloaded noun.** The user says "account" — do they mean the *person* or the *login*? "Group" — the household, or the set of people on one expense? When one word is carrying two concepts, name both and make them pick the canonical word for each. This is the single highest-value move in the interview: an ambiguous noun here becomes two contradictory schemas forty stories downstream.
- **Stress-test the loop with a concrete scenario.** Invent a specific case at the edge — "two people pay for the same thing at once," "someone leaves halfway through the month" — and make them tell you what the product does. Vague relationships collapse the moment you force a real example through them.
- **Cross-check answers against each other.** If they said it *won't* do X (a non-goal) but the daily loop seems to need X, surface the contradiction now. One of the two is wrong and only they can say which.

Capture the sharpened nouns as a **draft domain language** in the PRD (below). You are not writing the canonical glossary — `design-author` owns that, as `DESIGN.md` §2.1 — you are handing it a head start and a record of which words were deliberately chosen over which rejected synonyms. A term you sharpened here is one `design-author` will not have to re-litigate blind.

## Set the build tier — this is a real decision, not bookkeeping

From the constraints, propose a tier and get agreement. Everything downstream keys off it.

| Tier | Choose when | Consequence |
|---|---|---|
| **small** | One builder can verify the work with executable checks. | Lean design doc, single build loop, no gates, no subagents |
| **orchestrated** | Independent review, specialized gates or coordinated work across separate components is required. | An orchestrator that reads the whole design and dispatches epic-sized units; walking skeleton first; full gates and composite review at join points |

Default to `small` when one person can build and verify the whole change. Choose `orchestrated` when an error could cause irreversible loss, expose sensitive data, or change financial balances without independent verification. Also choose it for required cross-component reviews or genuinely independent work streams that warrant coordination. Parallel writes still require isolation. A shared database may force serial execution even with independent review.

Record the concrete failure to prevent, who verifies it and how, and any independent work streams. Estimate stories for planning only. Never change tier solely because the count changes.

**Write the tier as a machine-readable marker in `PRD.md`**, on its own line:

```
<!-- TIER: small -->
```

Five separate skills read this: `design-author` scales the design's depth by it, `stack-decide` rebuilds the gate manifest against it on a re-tier, `harness-forge` sizes the harness by it, `plan-lint` checks the required controls against it, and `setup-project` records it. A tier buried in a prose sentence ("small build, call it 3 weeks") is a tier none of them will find, and they will each silently default — to different things.

## Output — `PRD.md`

```markdown
# PRD — <name>

## What
One paragraph. What it is, in plain words. No positioning, no vision.

## Who
The specific person. How many at once. What they're like.

## The daily loop
A numbered, concrete, timed narrative. This is the most important section.

## The moment of value
The one thing that, if it works, makes this worth having.

## What "wrong" looks like
The failure mode that would make them stop using it.

## What matters (ranked)
The three or four properties that actually constrain the build.

## Explicit non-goals (v1)
At least four. Each one a thing it will NOT do.

## Domain language (draft)
The nouns you sharpened in the grill, each with its chosen word and the synonyms you ruled out.
`design-author` owns the canonical glossary (§2.1); this is a head start, not the contract.
- **<canonical term>** — <one-line meaning>.  (not: <rejected synonyms>)

## Constraints
Team size · timeline · platform · anything already fixed.

## Build tier
<!-- TIER: small -->
**Tier: small** — estimated ~12 stories.
Rationale: <failure to prevent, verification method and owner, coordination needs>.

## Deliberately undecided
Things the user has NOT decided, and does not want decided for them.
Each becomes an OQ. Do not resolve these downstream.
```

Route every undecided item to `OPEN_QUESTIONS.md` as `OQ-NNN`, marked **RESERVED — do not resolve**. `design-author` and `stack-decide` both read that file and are forbidden from answering them.

## Self-check

- [ ] The daily loop is a narrative with a time budget, not a capability list.
- [ ] At least four explicit non-goals.
- [ ] Every overloaded noun was grilled to a single concept; the draft domain language records the chosen word and the rejected synonyms.
- [ ] "What wrong looks like" is answered.
- [ ] Build tier set, with agreed verification and ownership rationale.
- [ ] Everything the user waved off is in `OPEN_QUESTIONS.md`, not silently resolved in the PRD.
- [ ] Reread the PRD as a stranger. Anywhere you'd have to guess, you did not ask enough.

## Return (~120 words)

- Product, in one line.
- **Build tier** + story estimate.
- The daily loop in one sentence.
- Non-goal count. OQ count (reserved).
- **The thing you are least sure they've thought through.** Say it. This is the last cheap moment to catch it — after this, it becomes a design decision, then an epic.
