# Upgrade and roll back the GitHub caller

This page is about the older [scenario review](scenario-review.md). For a Python project with tests, delete its caller and copy the [new workflow](pull-requests.md) instead. The new workflow leaves existing comments alone, so delete an old Undertow comment by hand.

Test the change on a disposable internal branch. Keep a copy of the complete previous workflow files, their pins and their grants. Preserve project CI, reviewed scenarios, probes and any dependency policy.

Installed callers keep working. They pin an exact commit, and nothing on this page is urgent.

## Replace the caller

1. Get the [current caller](scenario-review.md#set-up-once). For a standalone build, check `undertow.yml` against `SHA256SUMS`. The file at that path inside Undertow's own workflows is a legacy callee.
2. Replace the old trigger and any copied callee in one reviewed change on the default branch. Keep one `.github/workflows/undertow.yml`, so that two review jobs never run in parallel.
3. Remove the `workflow_dispatch` trigger and the `adopt` job if you have them. They could commit a test to a PR branch, and the current version has no such job. This also removes the `contents: write` grant. The [remaining grants](../SECURITY.md#github-actions-permissions) are contents read, Actions read and pull requests write.
4. Open a PR that changes a typed threshold from `>= 100` to `> 100`. Expect one comparison, two matching controls and one comment that shows the current head.

A comment left by an earlier caller is updated or cleared by the next review.

### Requirements overrides

A legacy `with: {requirements: pins.txt}` line under `review:` selects one reviewed target file for both Python installations. Keep the same literal path on the target and PR branches. Remove the override in a separate reviewed change to use [per-commit manifests](scenario-review.md#project-dependencies).

## Restore the previous version

Restore the saved files, pins and permissions together through normal review, then start a fresh comparison. The earlier publisher cannot verify a comment that the current version left, so delete that comment by hand. Changing workflows leaves existing test commits and past evidence intact.

| Earlier caller | What a restore brings back |
| --- | --- |
| Both calls at `17d7811dab5700572c585a149ead189273af16da` | A manual form that previews a choice with read access only. |
| Both calls at `c6aecbfc8924cf95af2449de1502fc28dc7d3b76` or `d298be5e9549b038e4cb4d0c8fb1b543705b411d` | A manual job that can commit one test, with `contents: write`. Follow its [archived guide](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/docs/pull-requests.md#choose-a-test). |
