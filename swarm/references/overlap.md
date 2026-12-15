# Reviewing possible overlap

Treat a warning as a question for the coordinator. Existing exact scope, brief and write rules still apply. The similarity check never changes reservations, merges tasks or contacts a model.

1. Compare both briefs and scopes. Check the requested result, topic, audience, platform, time window, source ID and write targets. Read the owner's findings before deciding to reuse them.
2. If the same evidence answers both requests, ask the owner for it and assign only the missing work. If the targets differ, keep both tasks. For independent verification, specify the uncertainty and a distinct method.
3. Record the decision before dispatch. Check unflagged work too, especially across languages.

For example, “List viewer questions from video X” and “Which questions did people ask under video X?” share the concepts `viewer`, `question`, `video` and `x`. Different scope labels can still describe the same work. Verify that X refers to the same upload and comment period.

## Reading the evidence

The local matcher normalizes spelling and a small English and Vietnamese vocabulary. Topic terms must match as sets. Some action and audience words may differ. At least two terms must match and the shared terms must cover 60% of the combined set. The score measures that fraction. It does not estimate probability. Equal scores favor earlier assignments. If both jobs declare writes, at least one path must overlap. A false `overlapping_writes` value means at least one job declared no writes.

Word order and repeated words are lost. Implicit targets, ambiguous labels and unfamiliar paraphrases can produce mistaken warnings or missed matches. Include dates, platforms and IDs in the brief. Scope labels are shown for judgment and do not affect the score.

## Board integration

Use `similar_jobs(db, brief, writes, current=name)` after queueing. Omit `current` for a standalone lookup. After a wave, pass the newly inserted reservations in order to `similar_jobs_batch(db, [(name, brief, []), ...])`. Each name maps to up to three candidates by default, drawn from prior tasks and earlier reservations. The batch scans tasks once and keeps a bounded number of candidates per term set for fixed limits. Separate lookups each scan the board. For a custom batch with writes, only the first `max(64, 4 * limit)` owners per term set are considered before checking paths.
