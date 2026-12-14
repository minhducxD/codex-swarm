# Codex Swarm

A Codex skill by Duc.

I built Swarm to see who’s doing what in a Codex run. Click a desk to read a worker’s assignment, check sources or send a question. The lead stays in your chat and checks the results.

![Swarm’s pixel panel with a simulated team](docs/panel.png)

## Install

1. [Download the ZIP from main](https://github.com/minhducxD/codex-swarm/archive/refs/heads/main.zip) and extract `codex-swarm-main`.
2. Copy **only the [swarm](swarm/) folder** into your [user skills directory](https://developers.openai.com/codex/skills/). Create missing folders as needed.

| System | Where to paste `swarm` |
| --- | --- |
| Windows | Enter `%USERPROFILE%\.agents\skills` in File Explorer |
| macOS | In Finder, press ⇧⌘G and enter `~/.agents/skills` |
| Linux | In your file manager, open `~/.agents/skills` with Ctrl+L |

Check for `skills/swarm/SKILL.md`. Open a fresh chat and restart Codex if Swarm is missing. Keep one copy. If Codex already finds Swarm in `~/.codex/skills`, update it there after finishing active runs.

## Try it without writing files

Paste this into Codex, then open the returned URL in a local browser.

```text
$swarm Give me just the local file URL for panel/index.html#demo in this skill. Do not create a board, start a server, launch workers or write files.
```

Look for **Simulation**. Select a worker in **Members** and try **Pause**. The 23 workers, model labels and replies are examples. Change `#demo` to `#small` and reload for five workers.

## Run a real task

You’ll need Codex with local skills and shell access, Python 3.10+ with `sqlite3`, and a writable local folder. Delegation requires native Codex subagents. No pip packages, Node.js or separate API key are needed for Swarm.

```text
$swarm balanced Review this README with at most two workers. Check the install steps and local links. Report findings only. Don’t edit project files or contact external services.
```

| Mode | How the lead assigns work |
| --- | --- |
| `$swarm` or `$swarm quality` | Default. Spend more effort on high-impact decisions. |
| `$swarm ultra` | Run independent tasks in parallel as capacity allows. Usage can rise. |
| `$swarm balanced` | Weigh quality, time and usage together. |
| `$swarm economy` | Reuse results and favor simpler checks. |

All modes except Ultra default to two open worker slots. Ultra has no fixed skill cap. You can set a limit in your prompt. Codex permissions, available models and usage limits still apply.

## Live panel

**Board** shows updates, **Shared** collects findings and **Graph** replays messages. In **Members**, pause, resume and stop send requests. Wait for acknowledgment or confirmed closure. Ask `$swarm check requests` in the original chat if a request is pending.

The viewer needs loopback access. If the side panel is unavailable, use the private link on the same computer. Add `--no-panel` after `$swarm` to stay in chat. Resume with the saved board path in the original project directory.

## Privacy and removal

Live runs save paths, messages, findings, thread IDs and settings locally. Keep secrets off the board. Anyone who can open the private viewer link can read the board and send requests. Normal Codex processing still applies.

Data lives in `%LOCALAPPDATA%\CodexSwarm` on Windows or `~/.local/state/CodexSwarm` on macOS and Linux. `SWARM_STATE_DIR` overrides this for all members using it.

To uninstall, finish runs, close the panel and remove the installed `swarm` folder. Saved boards remain. Delete unwanted data separately after viewers exit. Viewers expire after 30 minutes without requests or eight hours total.

[Skill instructions](swarm/SKILL.md) · [Dependencies and tests](docs/testing.md) · [Jersey 10 font license](swarm/panel/OFL.txt)
