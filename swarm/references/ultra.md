# Ultra research

Use this workflow for a broad evidence search or an explicit request for many researchers. The user’s brief sets the quality bar and budget. Protect both. Keep the lead available for decisions. Use [worker ownership and handoffs](teamwork.md) first. Give synthesis, writing, analysis, production changes and end-to-end checks real owners. Research staging creates read-only assignments. Reserve the people building the result separately. Map actual required inputs with `link`. Assign a captain to coordinate a large cohort with shared questions and a single operator for any constrained session. The lead should not become the default collector or author.

## Decide the team from the evidence

1. Define the deliverable and acceptance checks. List the evidence that could change a decision. Distinguish discovery, evidence extraction, comparison, counterexamples and verification. Start known independent work immediately, then refine new assignments as material arrives.
2. Divide each broad discovery category by real ownership boundaries. For example, six topic groups with five distinct creator cohorts each yield 30 independent discovery jobs **if** the cohorts are accessible and different. A separate analyst can compare within-creator results once the first two records arrive. Verifiers can check decisive figures or search for contrary evidence. Avoid sending every worker to gather the same posts.
3. Give each worker exclusions, a stable scope and a compact return format. For a public video study collect the URL, creator, publication date, observation date, metrics actually visible, timestamp of the hook, evidence for the claim, and limitations. Do not infer watch time from views. Deduplicate by content ID and reuse the original evidence. Use one operator for a constrained browser session and parallelize analysis of separate saved material.
4. Treat new categories and remaining evidence gaps as candidates for more workers. Distinguish a requested **target** from an explicit **maximum**. Honor the target when useful and permitted. A target does not grant wider permissions or a budget override. Never make duplicate work to reach it.

## Stage and refill

Run commands from the original project with `python -B "<board.py>" --board "<db>"`. Use a temporary UTF-8 JSON file outside the project or `research --plan -` with JSON on stdin. Supply the full known list of distinct ready slices. Add dependent work later. This small format example is not a staffing recommendation.

```json
[
  {
    "group": "projects",
    "brief": "Check each assigned creator's original demos against their own baseline",
    "effort": "high",
    "slices": {
      "alpha": "Only the supplied Alpha creator list, last 90 days",
      "beta": "Only the supplied Beta creator list, last 90 days"
    }
  },
  {
    "group": "comments",
    "brief": "Extract unanswered viewer questions from the supplied exports",
    "effort": "xhigh",
    "slices": {
      "early": "Rows 1 through 200",
      "late": "Rows 201 through 400"
    }
  }
]
```

- Use short lowercase keys beginning with a letter, followed by letters, digits, underscores or hyphens. Stable `group/slice` identifies the work. The worker name is `group-slice`. Keep scope keys stable for a retry. Use a fresh key for a genuinely different assignment. Groups can have different efforts, and you can reserve just one member with an adjusted effort using `reserve NAME --effort LEVEL`.
- `research --plan FILE` queues read-only work, interleaving topics. Inspect `reused` and `similar`, compare meaning with existing `shared` findings, and cancel redundant queued tasks by name before dispatch. Repeating identical input reuses existing owners. Queue only ready work. Keep planned follow-ups in the lead's notes until their dependencies are ready.
- `research --take N` atomically reserves up to N available slices, respecting any board ceiling and occupied slots, including outstanding reports. Use `research --take auto` only if all remaining ready slices can run. Neither command starts a thread. Launch the returned reservations using the host, bind each ID and give each member the [worker protocol](../SKILL.md#worker-protocol-to-include-in-each-brief). Set channels and parents before binding. Use the number of unresolved decisions and deliverables to decide when an area needs a captain. A captain can combine many source checks for the editor. Create dedicated verification assignments separately.
- If capacity is unknown, start a manageable batch, observe **successful work**, then expand promptly. A returned ID alone does not prove that a request succeeded. Overlap later launches with running work. Check for signals after each batch. Close verified threads and refill available slots while others continue. Keep work queued when permissions or quotas constrain it.
- `research` returns staffing and remaining coverage. `recorded_binds` counts recorded bindings including replacements. `open_threads` and `peak_open` track bound open threads, including reported workers awaiting closure. The peak begins with the first instrumented bind. `unbound_reserved` means reserved without a recorded ID. Closed jobs can include cancellations. Check host events and reports for successful starts, actual live work and completed deliverables. Include the reason when a target is missed.

## Recover capacity

A burst of HTTP 429 errors calls for a reduction in dispatch pressure. Inspect the actual host error. Distinguish a concurrent request limit from a time-window send limit, a data-source throttle or account quota. Avoid blaming a provider without evidence.

1. Stop new work on the affected route. A planned research worker's `pulse NAME quota "evidence"` pauses bulk dispatch. For errors outside that worker use `research --hold "reason"`. This blocks further `research --take` reservations. Never work around the hold via a different command. Healthy workers and independent local checks can continue.
2. Reconcile attempted starts with actual host IDs. Unreserve only confirmed unstarted reservations. Preserve completed evidence. For an ended bound thread follow [quota recovery](coordination.md#reuse-context-and-recover-quota). Keep the original scope. Never mark an interrupted worker as a successful result.
3. Respect any retry time. For concurrency, wait for a real slot. For a windowed limit, wait for confirmed availability. Resume cautiously with one allowed retry on the affected route. Once confirmed, use `research --resume "evidence"` and expand from a smaller batch. A repeated refusal should stop further attempts until conditions change. If no authorized progress remains, report the unresolved work and exact resume path.
