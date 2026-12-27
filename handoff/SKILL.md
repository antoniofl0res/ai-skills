---
name: handoff
description: Produce a concise, cold-start-ready session handoff brief summarizing asks, verified findings, actions executed vs. not executed, ruled-out paths, artifacts, and prioritized pending points / next steps. By default, writes a dated Markdown handoff report to the active workspace/project folder (falling back to `OneDrive - MSF\Documents\Claude\handoffs\`) unless the user asks for chat-only or another location. Use whenever the user types "/handoff" or asks to hand off, wrap up, pause, summarize a session for later, prepare a resume prompt, or transfer work to a new chat, agent, or collaborator. Also trigger automatically when loop-engineering exits on a boundary/stall or a multi-step session ends with unresolved pending items or blocked actions. Do NOT trigger for short single-turn Q&A with nothing to resume, document/paper synthesis (evidence-distiller), pre-action risk gating (preflight), mid-run stall recovery (loop-engineering), or post-execution defect auditing (stress-test).
---
# Handoff

A session-continuity skill that distills an active or ending conversation into a
cold-start-ready state transfer brief. It completes the agent lifecycle
alongside `preflight` (before acting), `loop-engineering` (during long runs),
and `stress-test` (before delivery): when a session pauses, hits a boundary, or
changes hands, the next session should resume in seconds without re-reading the
transcript, repeating failed paths, or mistaking proposals for executed work.

## When to use (and when not to)

**Manual triggers:**

- User invokes `/handoff` or asks to "wrap up", "pause and save state",
  "summarize this session so I can pick up later", "write a handoff brief", or
  "give me a resume prompt for a new chat".
- User is transferring work to a collaborator, a fresh conversation, or another
  agent/tool.

**Auto-trigger (proactive):**

- `loop-engineering` hits a countable boundary, stall, or persistent failure and
  must escalate cleanly instead of pushing further.
- A multi-step session concludes with unexecuted blocked actions (for example,
  pending `preflight` gates or unapproved external writes) or open pending steps
  that the user will need to resume. Optional next-step suggestions or UI
  follow-up/elicitation chips do not count as unresolved pending items and must
  not fire the auto-trigger.

**Do NOT trigger for:**

- Short single-turn Q&A or self-contained tasks with no open state to carry over.
- Passive or ambient attachment during normal Q&A (even if `handoff` is
  pre-selected at chat start) when there is no wrap-up, stall, block, or
  explicit handoff request.
- Summarizing external papers or files (use `evidence-distiller`).
- Pre-action risk checks (use `preflight`), mid-run recovery (use
  `loop-engineering`), or output verification (use `stress-test`).

## Proportional depth

Match handoff depth to session complexity. Do not produce a 1,000-word brief for
a 4-turn session.

| Profile | When to use | Target length | Sections to include |
|---|---|---|---|
| **Quick** | Focused session (<10 turns), few artifacts, clear next step | 150-350 words | Header, Asks & Status, Key Findings (verified vs. unverified), Executed vs. Not Executed, Pending & Next Steps (plus 1-2 line Resume Prompt) |
| **Full** | Deep/Marathon session (10+ calls), multi-file workspace, blocked mid-flight, or cross-agent transfer | 350-750 words | All Quick sections + Ruled Out / Dead Ends, Artifacts & State, and a copy-paste Resume Prompt |

## Output default and escape hatch

- **Default (write report to folder + brief chat reply):**
  - **Target folder:** Active workspace/project directory for the session. If
    there is no active workspace/project folder, fall back to
    `C:\Users\Antonio Flores\OneDrive - MSF\Documents\Claude\handoffs\` (create
    the directory if missing; never write to local non-synced
    `C:\Users\Antonio Flores\Documents\`).
  - **Filename:** `HANDOFF_YYYY-MM-DD_<short-descriptive-title>.md` using a
    concise 2-5 word lowercase hyphenated slug of the session topic (for
    example, `HANDOFF_2026-12-27_ahd-reorg-phase3.md`). Never clobber an
    existing handoff file; if that filename already exists, append `-2`, `-3`,
    etc. before `.md`.
  - **Chat reply:** After writing the file, keep the chat response concise:
    provide the saved file path (as a clickable link when supported), a 1-line
    status summary, and the copy-paste-ready **Resume Prompt** from Section 7 so
    the user can immediately resume in a new chat without opening the file.
- **Language:** Match the user's conversation language (or an explicitly
  requested target language) for prose and template headings; keep file paths,
  filenames, code/repo identifiers, and the `[Unverified]` status tag
  consistent.
- **Escape hatches / Overrides:**
  - **Chat-only:** If the user explicitly requests chat-only output (for
    example, "in chat", "no file", or "don't save to disk") or the runtime has
    no writable filesystem access, emit the full handoff brief directly in chat
    as clean, copy-paste-ready Markdown (noting when file writing was skipped
    due to environment constraints).
  - **Custom target:** If the user specifies another directory, filename (for
    example, a single rolling `HANDOFF.md`), or format, honor that override.

## Workflow

### Step 1 - Audit session state before writing

Before drafting, ground every item in actual tool outputs, workspace files, or
explicit user statements from the session:

1. **Separate executed from proposed.** Only list an action as *Executed* if a
   tool response confirmed completion or the user explicitly confirmed it.
   Drafted emails, staged commands, confirmation-gated calls still awaiting
   approval, and `preflight`-blocked actions belong under *Not Executed*.
2. **Tag epistemic status.** Distinguish confirmed facts and verified file
   outputs from inferences or stale observations. Mark anything not directly
   re-verified as `[Unverified]` so the next session checks before trusting it.
   For time-decaying verified facts (for example, live traffic, prices,
   availability, or API status), append an inline timestamp and re-check cue
   (for example, `as of YYYY-MM-DD HH:MM, re-check before acting`) instead of
   inventing a separate tag.
3. **Pull `loop-engineering` state if active.** Carry over the exit contract
   status, verified state, and ruled-out hypotheses so the next session does not
   re-run dead ends.
4. **Run an Exposure check (`preflight` rule).** Never include raw secrets,
   API keys, tokens, passwords, `.env` contents, or unrequested sensitive
   personal data in a handoff. Reference where credentials live (for example,
   "local `.env`"), never their values.
5. **Expire one-shot overrides.** If the user granted a `preflight` Safe
   override during this session, record that it applied to that execution only;
   the next session must re-gate destructive or external actions fresh.

### Step 2 - Assemble the handoff brief

Use the template below. Omit any empty optional section rather than writing
"None" across five headings. Keep bullets tight, concrete, and chronological or
priority-ordered.

```markdown
# Session Handoff - [Short Topic Title]

- **Status:** [Complete with follow-ups / Paused mid-flight / Blocked]
- **Date:** [YYYY-MM-DD]
- **Exit contract:** [Original done-condition and how far it got]

## 1. Session Asks & Scope

- **Original ask:** [1-2 sentences capturing the user's goal]
- **Scope changes / decisions:** [Key pivots, constraints, or trade-offs agreed during the session]

## 2. Key Findings (verified vs. unverified)

- [Concrete verified finding, metric, or root cause]
- [Decision made and why]
- [Unverified] [Any inference or unchecked assumption the next session must confirm]

## 3. Actions Executed vs. Not Executed

**Executed (confirmed):**

- [Action] - [Exact result, file path, link, or state change]

**Not executed / Deferred / Blocked:**

- [Action] - [Reason: blocked by preflight gate / awaiting user confirmation / tool error / deferred out of scope]

## 4. Ruled Out / Dead Ends (Full mode or when applicable)

- [Approach or hypothesis tried] - [Why it failed or was rejected, so it is not repeated]

## 5. Artifacts & Current State (when files or external items exist)

- `[path or link]` - [Role and current state: final / draft / partial / uncommitted]
- **Environment state:** [Clean / dirty workspace, active branch, open background tasks, or pending external approvals]

## 6. Pending Points & Next Steps

**User input / decisions needed:**

1. [Specific question, approval, or missing input required to unblock]

**Next steps (in order):**

1. **Immediate next move:** [Single concrete first action to resume cleanly]
2. [Subsequent step]
3. [Subsequent step]

## 7. Resume Prompt (1-2 lines / ~25-45 words in Quick mode, staying within the 350-word cap; full version in Full mode)

> Continue [topic]. Context: [2-3 sentences of verified state + exact artifact paths/links]. Handoff file: [saved path; omit in chat-only mode]. Already ruled out: [dead ends]. Do not repeat [executed actions]. Start with: [immediate next move].
```

### Step 3 - Self-check before delivering

Verify six invariants before delivering the handoff:

- **Cold-start test:** Could a fresh agent with zero access to this transcript
  execute the immediate next move without asking what happened?
- **No phantom execution:** Every item under *Executed* is backed by a confirmed
  result; every unapproved or failed item is under *Not Executed*.
- **No stale or invented paths:** Every file path, URL, branch, or artifact name
  matches verified session state.
- **No secret leakage:** Zero credentials, tokens, or sensitive values appear in
  the brief.
- **Signal-to-noise:** Short enough to scan in under 60 seconds; no raw tool
  logs, redundant prose, or play-by-play narration.
- **File written & non-destructive:** Unless chat-only was requested or disk is
  unavailable, the report is saved to the resolved folder under a non-clobbering
  `HANDOFF_YYYY-MM-DD_<short-descriptive-title>.md` filename, and the chat reply
  contains the saved path plus the Resume Prompt.

## Gotchas

- **Confusing "drafted" with "done":** A drafted message, unapplied patch, or
  pending confirmation card is NOT executed. Put it under *Not Executed* with
  its exact status.
- **Transcript replay:** Summarizing turn-by-turn ("First we tried X, then you
  said Y") wastes tokens. Organize by current state, decisions, and next steps.
- **Dropping dead ends:** Omitting what already failed guarantees the next
  session will try the same broken approach again. Always log ruled-out paths
  when debugging or researching.
- **Over-broad next steps:** "Finish the report" is not a next move. Specify the
  exact first concrete action ("Fill Section 3 table from `results.csv` and run
  `stress-test`").
