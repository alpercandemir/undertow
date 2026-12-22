# Upgrade and roll back the GitHub caller

Use a trusted disposable internal branch. Have a maintainer keep a copy of
the complete previous workflow files and the exact commit where they worked.
Preserve project CI, reviewed root scenarios, probes and any dependency policy.

## Identify the starting point

| Installed version | What to preserve |
| --- | --- |
| Standalone job or local reusable workflow | The event job, copied callee, all grants and any literal requirements input. |
| Read-only decision preview | Both calls at `17d7811dab5700572c585a149ead189273af16da`. The form previews a choice with read access. Automatic review can generate both test options. |
| Earlier write-capable caller | Both calls at `c6aecbfc8924cf95af2449de1502fc28dc7d3b76`. Automatic review creates no tests. A new decision can commit one. Restoring this version retains write access. |

## Replace the caller

1. Check the [caller](pull-requests.md#set-up-once) and its successful CI. For a standalone build, check `undertow.yml` against `SHA256SUMS`. Confirm both external calls use its full workflow SHA.
   The file at that path inside Undertow's own workflows is a legacy callee.
2. Replace the old trigger and any local callee in one reviewed change on
   the default branch. Keep one `.github/workflows/undertow.yml`. Check
   [requirements overrides](#requirements-overrides) before
   changing dependency selection. Do not run two review jobs in parallel.
3. Check the three internal PR events (opened, reopened and synchronize)
   and one manual dispatch with `skip` as default. The review call grants
   contents and Actions read plus pull requests write. The manual call
   grants Actions and pull requests read plus contents write. Verify the
   [actual job grants](../SECURITY.md#github-actions-permissions)
   in the run. Only the writer can change the branch.
4. Start a fresh PR branch with the same caller. Change a typed payment
   threshold from `>= 100` to `> 100`. Check for one comparison, two
   matching controls and one current advisory comment. Check the attempt,
   head and finding before [choosing](pull-requests.md#select-one-finding).
   Inspect the one-file commit and project CI separately.

### Requirements overrides

A legacy `with: {requirements: pins.txt}` line under `review:` selects one reviewed target file for both Python installations. Keep the same literal path on the target and PR branches. Remove the override in a separate reviewed change to use [per-commit manifests](pull-requests.md#project-dependencies). Other edits to the generated caller can prevent test adoption.

## Restore the previous version

Restore the saved files and permissions together through normal review.
Compare the entire caller with the saved version, including both pins and
triggers. Start a fresh comparison on the restored pair. Check the comment,
artifact types and effective permissions against the original run. A previous
reference or a rerun cannot authorize a new commit. Inspect any pending or
uncertain writes before proceeding. Changing workflows leaves existing
test commits and past evidence intact.

To disable writes, restore a read-only caller and its grants. Rolling back to a write-capable version still permits test commits.

## Tested transition

The [GitHub trial](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/evaluation/evidence/23-hosted-evidence.json) upgraded the read-only preview to `d298be5e9549b038e4cb4d0c8fb1b543705b411d` and restored the old file byte for byte. The fee at 100 changed from 0 to 5 at all three stages. The upgrade produced only the review archive. The rollback restored both verified options and the preview warning. Manual contents access changed from read to write on upgrade and back to read on rollback.
