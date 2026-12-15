# Isolated author copies

Use this optional workflow for parallel authors who need separate checkouts. It works the same way in Codex and Claude Code, in all four modes. Keep normal reservations and disjoint write scopes. A clone separates files, but does not restrict an author's access to the machine.

## Before starting

- Start the board at the root of a trusted local Git checkout with a committed `HEAD`. Run **every board command from that original directory**, including reports and cleanup. Pass the same absolute board path each time. Set only the author's editing and test directory to the returned `path`.
- A copy contains the committed snapshot at creation. Local staged, unstaged, ignored and untracked files stay in the original checkout. If work depends on them, coordinate with the lead before proceeding. Never stash, reset or commit the owner's work to prepare a copy.
- Allow space for a full local clone per author, including Git history. Each lives in a private `ws-<random id>` directory beside the board database. To choose another local disk, set `SWARM_STATE_DIR` **before creating the board**, outside the project, and keep it set for that board. Use a trusted private directory.
- Git is required only for this feature. Creation uses a local path with `--no-local` to transfer committed history without hardlinks or copying the source’s loose object store. The helper removes `origin` and checks out a detached commit. No remote fetch, push, submodule initialization or LFS download is part of this workflow. Repositories requiring custom checkout filters, borrowed objects or missing objects may need a different setup.
- Follow the host's project and filesystem rules. These copies are independent clones. If you separately use **Codex Desktop** worktrees for an owned repo, use `git worktree add` under its approved `~/.codex/worktrees/<name>/<repo>` location (on Windows, `%USERPROFILE%\.codex\worktrees\<name>\<repo>`) and attach the checkout to the chat using the host's attachment tool. Keep the original board working directory.

## Assign a copy

Replace the quoted placeholders below with the script and board paths. For a new assignment, queue and reserve first. Skip those two steps for an already reserved author.

```text
python -B "<board.py>" --board "<board>" queue docs "Update the setup guide" --write docs/setup.md
python -B "<board.py>" --board "<board>" reserve docs --effort medium
python -B "<board.py>" --board "<board>" workspace docs create
python -B "<board.py>" --board "<board>" workspace docs status
```

Creation requires a reserved worker with declared writes. Record the returned absolute `path` and commit `base`. Give the author that directory and the original scope. Bind and report through the existing board workflow. Creation neither launches a worker nor changes its reservation. A second create fails to prevent overwrites. Use status to recover the existing path.

## Review and integrate

1. Stop edits. Obtain the author's changed paths, checks and limitations. Ask for uncommitted work only. Check `workspace docs status` and compare `base` to the original project's current `git rev-parse HEAD`. If it moved, review the intervening changes. Check the original `git status` for local work too.
2. Review all changes against the **recorded base**, including new and ignored files. Inspect scope, binaries and secrets. For a new approved file only, the author can use `git add -N -- <file>` **in the copy** to include it in a diff. Use a fresh, unused absolute patch filename outside both checkouts. Git's output option preserves binary patch bytes across shells.

   ```text
   git -C "<path>" status --short --untracked-files=all --ignored
   git -C "<path>" diff --no-ext-diff --no-textconv "<base>" --
   git -C "<path>" diff --binary --no-ext-diff --no-textconv --output="<new.patch>" "<base>" -- docs/setup.md
   ```

3. The lead reviews the patch and integrates one author at a time in the original project. If a target contains local work or the patch conflicts, stop and reconcile manually. Preserve both versions. For a reviewed patch on clear targets, run `git apply --check "<new.patch>"`, then `git apply "<new.patch>"` only if authorized. Inspect the resulting diff and run the combined tests. Report what was actually integrated. Nothing automatically merges, commits or pushes.

## Cleanup

Stop all writers and close a bound worker through the normal board flow. Keep the copy until the result is reviewed and verified. Check status again before removing the copy.

```text
python -B "<board.py>" --board "<board>" workspace docs remove
```

Removal deletes a verified clean copy at its base and clears its registration. It refuses dirty, staged, untracked or ignored files, hidden index entries, nonempty submodule directories, extra commits in refs or reflogs, and active Git operations. There is no force option. Applying a patch leaves the author's changes in the copy.

To keep the work, **move the entire stopped clone, including its hidden Git directory, to a new unused archive location**. Verify the archive and its contents. Status at the old path then reports `missing`. Remove clears only that registration. If the directory was replaced, inspect it manually. Never delete a replacement to satisfy a board entry. Treat Git metadata and empty directories as disposable in a clean copy. Archive first if they matter. Board cleanup and the filesystem are separate, so inspect both after an interruption.
