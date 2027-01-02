# Working on Bustime

Before you add, change or fix anything, raise a pull request or publish a release, read `.claude/skills/add-feature/SKILL.md` and follow it from start to finish. This applies to small changes too.

The steps most easily missed:

- Start each change on its own branch from the latest `origin/main`, even if the session opens on another branch.
- Set the new `version` in `custom_components/bustime/manifest.json` in the same PR as the change.
- Once the requestor says the PR is merged, publish the GitHub release.
