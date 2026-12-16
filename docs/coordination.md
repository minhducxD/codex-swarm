# What Swarm can coordinate

Both apps use the same Python and SQLite board. Your selected model leads the work. The pixel room, chat controls, four modes and optional Persistent lead stay available. The board has no default worker ceiling. Actual capacity depends on the host, account and any limit you choose.

[Google Antigravity’s Swarm](https://antigravity.google/docs/swarm/) provided the reference workflow. The comparison below covers coordination behavior. This package runs inside Codex and Claude Code through each app’s own tools.

| Workflow | How it works here | Boundary |
| --- | --- | --- |
| Detect stalls | The Overview and lead inbox flag waits, circular dependencies, blockers and three minutes without progress. | The lead checks actual thread status. No permanent timer wakes a sleeping chat. |
| Verify independently | Assign a read-only verifier to one or more authors. Record evidence, request repairs and recheck revisions. Open checks block completion. | The lead still verifies the combined result. |
| Group conversations | Subscribe members to topics, filter the feed, preserve history and address a person directly. | Any member can inspect the shared record. Native follow-up may be needed to wake someone. |
| Delegate to helpers | Captains collect helper reports. The board tracks parents, capacity and unfinished children. | The lead dispatches for a captain when nested workers are unavailable. |
| Avoid repeated work | Compare stable scopes, writes, sources and possible English or Vietnamese paraphrases before dispatch. | Similarity is a local vocabulary-based hint. The lead decides whether the questions mean the same thing. |
| Follow progress | Overview shows counts, signals, channels, review evidence and completion. Click a worker for details and controls. | It summarizes recorded activity. It cannot see private model reasoning. |
| Reuse prior work | Follow up on the same open thread or give a replacement a compact handoff with findings and messages. | A closed thread's private conversation is not copied. |
| Separate coding work | Create independent Git copies of a committed snapshot, inspect changes and integrate reviewed patches in sequence. | Requires Git, local disk and an accessible project. Copies do not enforce permissions. |
| Recover from quota | Flag the blocked route, keep the assignment and record a confirmed retry, authorized switch or replacement. | The host determines availability. The board cannot change accounts, bypass quota or purchase usage. |

## What changes in Ultra

The lead keeps the same standards as Quality and spends more effort on parallel coverage. The [research queue](../swarm/references/ultra.md) distributes independent evidence slices across topics and tracks unlaunched reservations separately. A recorded binding only means the host returned an ID. The lead checks successful work before increasing concurrency and pauses bulk dispatch on quota signals.

## Ownership through delivery

Use [the collaboration guide](../swarm/references/teamwork.md) for software, writing, design, research and operational tasks. The coordinator delegates production and stays available for decisions. Captains manage areas when coordination is substantial. Integrators own combined outputs and end-to-end checks.

The board records required inputs, routes each report to its checker and releases the current version to downstream workers after approval. Only the assigned recipient can record acceptance under its board name. Scope and identity are cooperative conventions on this local board. It does not authenticate identities or enforce filesystem isolation. Track the result of each handoff in Overview. A receipt names the report used and evidence supplied by the consumer. Review the actual output before final sign-off.

[Peer questions](../swarm/references/coordination.md#peer-questions) work in all four modes. A direct native nudge depends on the tools the host grants that worker. The lead can nudge an open thread if the worker cannot. Ordinary channel posts remain silent.

For concrete commands, see [coordination and recovery](../swarm/references/coordination.md), [checking overlap](../swarm/references/overlap.md) and [isolated workspaces](../swarm/references/workspaces.md).

[Back to installation](../README.md)
