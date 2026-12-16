# Codex Swarm

A pixel workspace for **Codex** and **Claude Code**, by Duc.

See who’s working on what. Click a desk to check a worker’s model, effort, assignment and sources. Send a question, change direction or pause the worker while the rest of the team keeps going.

Open **Overview** to see progress, stalled tasks and verification results. Filter the Board by channel to follow one group. The lead can reuse earlier findings, route helpers through a captain and put parallel authors in separate Git copies.

## Install from chat

Paste this into **Codex** or **Claude Code** on your computer. If your app can’t open GitHub, attach the [repository ZIP](https://github.com/minhducxD/codex-swarm/archive/refs/heads/main.zip) with the same message.

```text
Install Swarm for this app across my projects from https://github.com/minhducxD/codex-swarm or the attached ZIP.
Follow docs/install.md, back up existing settings and verify the install without starting workers.
Set this app’s per-session subagent ceiling to 10,000 if supported.
```

The last line raises the limit for **all projects in that app**. Leave it out to keep your current setting. The lead chooses the team size. More workers can use more of your plan.

![Swarm’s pixel panel showing a simulated team](docs/panel.png)

## Try it

Start a fresh chat in a project. Use `$swarm` in Codex or `/swarm` in Claude Code.

```text
$swarm Review this project’s README. Check the setup steps and links. Report findings only.
```

```text
/swarm ultra Research five content ideas. Split the research by audience and avoid duplicate sources.
```

**Quality** is the default. **Ultra** prioritizes parallel work, **Balanced** weighs time against quality, and **Economy** favors lower usage. Add “use at most three workers” to limit one run.

[Teamwork](swarm/references/teamwork.md) applies in all four modes. The lead sets priorities and judges the result. Workers own the deliverables, ask each other for missing inputs and resolve failed checks with their verifier. For a combined product an integration owner brings the pieces together. Open **Overview → Handoffs** to see what is waiting, ready or accepted and how a result was used.

For a large study, [Ultra](swarm/references/ultra.md) divides broad topics into separate source sets. It stages distinct assignments, grows the team as useful work starts and refills open slots. Overview separates open threads from reservations. A quota signal from a planned research worker pauses bulk dispatch until the lead checks capacity.

Workers can [ask each other questions](swarm/references/coordination.md#peer-questions). They can notify an open peer through native messaging where available. Otherwise a waiting peer reads the question on the board or the lead follows up. Controls and closed threads are respected.

Swarm asks **Codex Desktop** and **Claude Code Desktop** to open the live panel beside your chat automatically. In Claude, use a local Code session with [Browser tools](https://code.claude.com/docs/en/desktop#preview-your-app) enabled. If the pane stays collapsed, press **Ctrl+Shift+B** on Windows or **Cmd+Shift+B** on Mac. Terminals and sessions without browser tools get a private local link.

Add “use Persistent for the lead” and select it in your app if supported. This works with any mode. Worker effort stays independent. Native concurrency, depth and quota still apply.

Use `--no-panel` for chat only. Panel requests take effect at checkpoints. Look for acknowledgment in **Members**.

**Reported** workers keep their desks while their threads are open. **Closed** workers leave the room automatically. Use **Members → Show history** to inspect a closed assignment or send a follow-up to the lead. A closed worker cannot wake itself. A replacement gets a desk when the lead reopens the assignment.

For a preview with no live workers, ask your app to show the offline Swarm demo. Live runs need local shell access and Python 3.10+ with SQLite.

[How the nine upgrades compare with Antigravity](docs/coordination.md) · [Setup and removal](docs/install.md) · [Skill](swarm/SKILL.md) · [Tests](docs/testing.md) · [Font license](swarm/panel/OFL.txt)
