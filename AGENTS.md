# AGENTS.md

This repository is Cayleb's GitHub profile. `README.md` is what shows on https://github.com/cayleb-james2008.

- Keep the README a short, accurate index of his current public projects, each described the way its own README describes it. Private repositories are never listed.
- `scripts/copy_guard.py` (run by the `copy-guard` workflow) freezes the README by hash and rejects counts, version pins, tables and removed topics. When a README change is approved, run `python3 scripts/copy_guard.py --print-hash` and update `EXPECTED_SHA256` in the same pull request.

## Repository standard

This is the default for every change, by every agent, in every repository Cayleb owns. Fleet (https://github.com/cayleb-james2008/fleet) is the reference repository; the full checklist is Fleet's `repository-stewardship` skill and its `references/github-presentation.md`.

- **README is true today.** It describes what the project is now, grounded in the code: `# Name`, one bold plain sentence on what it does and for whom, a `&nbsp;·&nbsp;` link strip, real screenshots if there is a UI, `## Install` near the top (an agent prompt plus one command, backed by `INSTALL.md` when installable), how it works, exact test commands, honest limits, license. Any change that makes the README wrong updates it in the same pull request.
- **Clean root.** README, LICENSE, SECURITY, CONTRIBUTING, CHANGELOG, INSTALL (when installable), manifest and lockfile, source, tests, docs, scripts, config dotfiles. Anything else at the top level needs a reason.
- **Never committed.** `node_modules`, build output, caches, agent scratch, run logs, review and audit dumps, captures, local editor state, `.env*`, home-directory paths, secrets, large media. Run output goes to gitignored folders or release assets. Add the `.gitignore` rule before the first run, not after.
- **Delete, don't park.** Dead code, stale docs, retired experiments and old plans are deleted, not kept "just in case". Git history keeps them.
- **Branches and commits.** Work on a branch, open a pull request, merge it once checks pass, then delete the branch. Small focused commits with Conventional Commit titles (`feat:`, `fix:`, `docs:`, `chore:`). No AI co-author trailers. Delete only fully merged branches. Never force-push `main` or rewrite shared history.
- **CI stays green.** Tests and lint run on every push and pull request, with minimal `permissions`, superseded runs cancelled, and third-party actions pinned.
- **One version** across manifest, `CHANGELOG.md` and the release tag.
- **Nothing private goes public.** No tokens, keys, private names, customer data or machine paths. If a secret was ever committed, report it: a new commit does not remove it from history.
