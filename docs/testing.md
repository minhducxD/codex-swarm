# Dependencies and tests

Only [swarm/](../swarm/) belongs in your skills directory. Run the checks below from the extracted repository root. They use disposable local data and synthetic assignments. They require no account or model calls.

## Runtime

- **Codex and Claude Code** load the same [SKILL.md](../swarm/SKILL.md) and coordinate native workers. Delegation, model metadata, reasoning levels and automatic side-panel opening depend on the host. The helper records assignments and requests. It cannot enforce file permissions, change a model or interrupt a thread.
- **Python 3.10+** with `sqlite3` runs [board.py](../swarm/scripts/board.py) and its sibling modules. Check your interpreter with `python -B -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version)"`. Use `py -3` on Windows or `python3` on macOS and Linux if needed. Board storage needs a writable local filesystem.
- **A modern browser** runs the pixel panel. The scripts, artwork and Jersey 10 font are bundled. The live viewer uses `127.0.0.1` and an available port. The static demo uses a local file URL ending in `index.html#demo`. Its icon is a copy of [the skill icon](../swarm/assets/swarm.png) because there’s no server to route the request. The [SIL Open Font License](../swarm/panel/OFL.txt) covers the bundled font.

## Python suite

No third-party packages are required. The suite uses temporary directories and local loopback listeners. It checks project isolation, ownership conflicts, concurrency, modes, shared sources, profile labels, requests, viewer startup and recovery, access checks and panel assets.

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

[Back to installation](../README.md)
