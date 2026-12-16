# Dependencies and tests

Only [swarm/](../swarm/) belongs in your skills directory. Run the automated checks below from the extracted repository root. They use disposable local data and synthetic assignments. They require no account or model calls.

## Runtime

- **Codex and Claude Code** load the same [SKILL.md](../swarm/SKILL.md) and coordinate native workers. Delegation, model metadata, reasoning levels and automatic side-panel opening depend on the host. The helper records assignments and requests. It cannot enforce file permissions, change a model or interrupt a thread.
- **Python 3.10+** with `sqlite3` runs [board.py](../swarm/scripts/board.py) and its sibling modules. Check your interpreter with `python -B -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version)"`. Use `py -3` on Windows or `python3` on macOS and Linux if needed. Board storage needs a writable local filesystem.
- **A modern browser** runs the pixel panel. The scripts, artwork and Jersey 10 font are bundled. The live viewer uses `127.0.0.1` and an available port. The static demo uses a local file URL ending in `index.html#demo`. Its icon is a copy of [the skill icon](../swarm/assets/swarm.png) because there’s no server to route the request. The [SIL Open Font License](../swarm/panel/OFL.txt) covers the bundled font.

## Python suite

The Python suite uses the standard library. Install Git for the disposable workspace tests. The suite uses temporary directories and local loopback listeners. It checks project isolation, ownership conflicts, concurrency, modes, shared sources, profile labels, requests, viewer startup and recovery, access checks and panel assets.

**Windows PowerShell**

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
```

**macOS and Linux**

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

To check a separate installation, set `SWARM_TEST_SCRIPT` to the absolute path of its `swarm/scripts/board.py` before running the tests. Leave it unset to test the copy in this repository.

## Optional browser check

Use a current Node.js LTS release, npm, Playwright and Chromium. The first two commands below download test dependencies. Run them in a disposable copy if you want to keep your checkout clean.

```sh
npm install --no-save --no-package-lock playwright
npx playwright install chromium
node tests/test_interface.cjs
```

If you already have Google Chrome, set `SWARM_TEST_CHANNEL` to `chrome` to use it and skip the Chromium download. The test uses `python` on Windows and `python3` elsewhere. Set `SWARM_TEST_PYTHON` to an interpreter executable if needed.

The check opens both offline simulations and a disposable loopback board. It exercises profile search, draft retention, messages, acknowledgments, pause, resume, stop confirmation, follow-ups and five viewport widths. Model names and thread IDs are fixtures. Passing these checks establishes local behavior only. Native agent dispatch, account limits, billing and skill discovery require separate checks.

The Overview checks also cover seven widths, channel filters, live signals, role and review details. For focused tests run `python -B -m unittest discover -s tests -p "test_coordination.py" -v`. The same command works with `test_workspace.py` or `test_similarity.py`. Set `SWARM_TEST_SCRIPT` to the absolute installed `board.py` path to exercise an installation.

## Dispatch and peer recovery

Run `python -B -m unittest discover -s tests -p "test_dispatch.py" -v` to check 100 synthetic assignments, duplicate handling, slot refills, quota holds, direct questions, control priority and stale thread protection. The browser test also checks that open thread counts appear in Overview. These local fixtures use zero native worker slots.

For a live peer check with explicit authorization, have a source worker report and leave its thread open. Have a writer use `ask` and `wake`. Confirm the actual answer event, whether sibling delivery was available, whether the lead handled fallback and that the submitted work stayed unchanged. Close both threads after verification.

## Test a handoff

Run `python -B -m unittest discover -s tests -p "test_handoffs.py"` and repeat with `test_notifications.py`. The tests cover revisions, direct checks, recipients, capacity, interrupted work and one-use notification instructions. The Chrome fixture exercises Overview with and without handoffs, safe text, history links and pagination.

For a live test use the [numbered example](../swarm/references/teamwork.md#example-with-a-required-input) on a disposable board. Verify that an actual author fixes a failed check, a verifier accepts the new revision and a consumer inspects it. Record whether delivery used a peer tool, inbox or lead-assisted wake.

## Optional live self-audit

Use an authorized host with real worker capacity. Request Quality mode, two independent checks and a separate verifier. Inspect the board for native bindings, a topic post, report evidence and a verification decision on each check. If a problem is found, correct it and ask for a fresh check before closing. End the actual workers, record their closures and confirm that `watch` shows a finished summary without unresolved work. This uses the host's plan and is separate from the automated suite.

## Optional Claude Code Desktop check

This manual check uses a Claude session. In a disposable local project with [Browser tools](https://code.claude.com/docs/en/desktop#preview-your-app) enabled, try these in the same chat.

1. Send `/swarm Show a new live board only. No workers.` The Browser pane should show **Board connected** beside the chat. If a tab loads while the pane stays hidden, check the shortcut guidance. Record tab loading and pane visibility separately.
2. Send `/swarm Reopen this board only.` Check that the same board and tab are reused. Other tabs and project launch settings should be untouched.
3. Send `/swarm --no-panel Check this board’s status only.` Expect a chat response with no browser calls or new link.
4. In a terminal session without Browser tools, repeat the first step. Expect a clickable local link that opens the live board.

[Back to installation](../README.md)
