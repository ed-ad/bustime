---
name: add-feature
description: The workflow for changing the Bustime integration, from feature branch to pull request to GitHub release. Use whenever asked to add, change or fix anything in this codebase, to raise a pull request, or to publish a new version or release notes, even if the request doesn't mention branches or releases.
---

# Add a feature to Bustime

Branch from the latest `main` → build → requestor approves → push and raise a PR → requestor merges → publish a release.

There are two points where you stop and wait for the requestor: approval of the work, and the merge. Never commit or push directly to `main`, and never merge the PR yourself unless they ask.

This repository is public. Keep home details out of code, tests, images, commits, PRs and release notes: addresses, stop and station choices, panel IP addresses, tokens. Use the sample data in `custom_components/bustime/display/demo.py` instead.

## 1. Branch from the latest main

```sh
git status --short
git fetch origin
git switch -c <branch_name> --no-track origin/main
```

- Branch from `origin/main` after fetching. The local `main` is often behind.
- If there are uncommitted changes, ask what to do with them. Don't carry them over or discard them.
- Name the branch after the feature in lowercase with underscores, such as `train_icon`.
- If you are already in a worktree on a new branch, rename it with `git branch -m <branch_name>` and run `git rebase origin/main`.
- Use one branch per feature. Don't add to a branch whose PR has already been merged.

## 2. Build it

Set up once per checkout, then run the tests:

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -t .
```

- Add or update tests in `tests/test_bustime.py` for changed behavior.
- If the display changes, render each affected mode and look at the picture: `.venv/bin/python preview.py morning <output.png>`. Save it outside the repository, unless you are updating the README pictures in `images/`.
- If a form field changes, update both `strings.json` and `translations/en.json`.
- Update `README.md` if what users see or set up has changed.

## 3. Set the version

Versions are `major.minor.patch`. Set `version` in `custom_components/bustime/manifest.json` on the feature branch, once per PR, counting up from the version on `origin/main`:

| Part | When | Example |
|---|---|---|
| major | Existing users must redo their setup, or something they rely on is removed | 0.7.0 → 1.0.0 |
| minor | A new feature | 0.7.0 → 0.8.0 |
| patch | A fix or small improvement | 0.7.0 → 0.7.1 |

Reset the parts to the right to 0. Confirm a major version with the requestor first.

## 4. Get approval

Show the requestor what changed, the test result, any preview pictures and the proposed version. Make changes until they say they are happy. Don't push or raise the PR before then, unless they ask for it or the session's own instructions require work to be pushed.

## 5. Push and raise the PR

Commit only the files you changed, by name. Then bring in anything merged since you started:

```sh
git fetch origin
git rebase origin/main      # if the branch is already pushed, use: git merge origin/main
```

If `main` has moved, check that the version is still one step above it, and run the tests again. Then:

```sh
git push -u origin <branch_name>
gh pr create --base main --title "<title>" --body-file <file>
```

Write the PR body as short bullets saying what changed for users, because the release notes are built from it. Include the new version. Give the requestor the PR link and wait for them to merge it.

## 6. Publish the release

Start only once the PR is merged:

```sh
gh pr view <number> --json state,mergeCommit
git fetch origin --tags
git show <merge_sha>:custom_components/bustime/manifest.json | grep '"version"'
gh release list
```

The tag must match the manifest version exactly, with no `v` prefix: `0.8.0`, not `v0.8.0`. If that version has already been released, stop and tell the requestor. Never move or reuse a tag.

Write notes covering every PR merged since the last release, not only this one. If there is no earlier release, cover what the integration does now. Leave out empty sections:

```markdown
## Before you update
- Anything the user must do. Always include this for a major version.

## New
- Snow now shows as grey bars on the rain chart (#6)

## Fixed
- ...
```

Describe what the user will notice, not the code. Then publish against the merge commit:

```sh
gh release create <version> --target <merge_sha> --title "<version>" --notes-file <file>
gh release view <version>
```

Give the requestor the release link.

If a merged PR didn't change `custom_components/`, users have nothing to update. Ask whether the requestor wants a release.

## If `gh` is missing or signed out

Ask the requestor to run `brew install gh` and `gh auth login`. If they would rather not, give them the title and text to paste into these pages:

- **PR:** `https://github.com/ed-ad/bustime/compare/main...<branch_name>?expand=1`
- **Release:** `https://github.com/ed-ad/bustime/releases/new?tag=<version>&target=main`. Check that `main` is still at the merge commit first.
