# Install Swarm in the current app

Use this guide when the user asks for installation. If they attached only `SKILL.md`, get the matching scripts and panel from [the repository](https://github.com/minhducxD/codex-swarm) or ask for the full ZIP if GitHub is unavailable.

1. Identify the app running this chat. Work locally for the current user. If the chat has no filesystem access, give the user the matching copy path below.
2. Read the files before installing. Check for Python 3.10+ with `sqlite3`. Use `python3`, `python` or `py -3` as available. Live runs require shell access and native subagents. Isolated author copies additionally require Git and a trusted local repository with a commit. The standard workflow needs no Git clone, database server or model API key for the board.
3. Copy **only** the repository’s complete `swarm/` folder into the matching location. Create missing directories. Finish active runs before updating. Back up an existing Swarm install outside skill discovery paths and preserve unrelated files. Keep a single installation per app.

| App | Installed file | User settings |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/swarm/SKILL.md` | `~/.codex/config.toml` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/swarm/SKILL.md` | `~/.claude/settings.json` |

On Windows, `~` is the user profile. Respect `CLAUDE_CONFIG_DIR` when set. For a custom `CODEX_HOME`, use its `config.toml` and `skills/swarm/` folder. If Codex already discovers Swarm in either user location, update that copy in place.

## Higher concurrency

Apply this step only if the user requested a higher ceiling. It affects all projects for this user in the selected app. Back up the settings file locally before editing. Preserve unrelated keys, permissions, provider and model settings. Respect managed policy. If an existing file is invalid or a version lacks support, leave it alone and report the limitation.

- **[Codex](https://learn.chatgpt.com/docs/config-file/config-reference)** — Set `max_concurrent_threads_per_session = 10000` in the single `[agents]` table. Replace the legacy `max_threads` alias if present. Avoid duplicate tables or keys.
- **[Claude Code 2.1.217+](https://code.claude.com/docs/en/env-vars)** — Merge `"CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": "10000"` into the existing top-level `env` object in [settings.json](https://code.claude.com/docs/en/settings). Create the object if absent. Use a string of digits.

Both settings require positive integers. The ceiling allows more parallel work when useful. Account limits and available resources still apply. Keep an existing higher ceiling unless the user wants a specific value.

## Verify and remove

Compare the installed files with the complete source `swarm/` tree. Include `references/`, `scripts/coordination.py`, `scripts/workspace.py`, all other scripts, the pixel panel and assets. A single Markdown file is insufficient. Run `python -B "<installed swarm>/scripts/board.py" --help`. Validate any edited config and check the effective setting when available. Report the install location, changed keys and backup location. In a new session check for `$swarm` or `/swarm`. Restart the app if necessary.

In **Claude Code Desktop**, use a local Code session. Swarm opens the running board through the built-in [Browser pane](https://code.claude.com/docs/en/desktop#browse-external-sites) when the app supports it. Check **Settings → Code → Browser tools** if you only get a link. No Chrome extension or project launch configuration is required. Leave the user's browser preferences intact during installation.

Live boards store paths, worker IDs, settings, messages and findings in `%LOCALAPPDATA%\CodexSwarm` on Windows or `~/.local/state/CodexSwarm` elsewhere. `SWARM_STATE_DIR` overrides the location. Keep secrets off the board. Anyone with access to the private local link can read the board and submit requests. The viewer exits after 30 idle minutes or eight hours total.

To uninstall, finish active work, close the viewer and remove the installed `swarm/` folder. Restore the previous concurrency value or remove the added key. Saved boards remain until you delete them separately.

[Back to Swarm](../README.md)
