# Upgrade and roll back the GitHub caller

Use a trusted disposable internal branch. Have a maintainer keep a copy of
the complete previous workflow files and the exact commit where they worked.
Preserve project CI, reviewed root scenarios, probes and any dependency policy.
The [earlier rollback](plans/16-actions-distribution.md#hosted-evidence)
covered the copied callee. A new build needs its own rehearsal.

## Identify the starting point

| Installed version | What to preserve |
| --- | --- |
| Standalone job or local reusable workflow | The event job, copied callee, all grants and any literal requirements input. |
| [Session 20](plans/20-review-decision.md#hosted-evidence) | Both calls at `17d7811dab5700572c585a149ead189273af16da`. The form previews a choice with read access. Automatic review can generate both test options. |
| [Session 22](plans/22-actions-reliability.md#handoff) | Both calls at `c6aecbfc8924cf95af2449de1502fc28dc7d3b76`. Automatic review creates no tests. A new decision can commit one. Restoring this version retains write access. |

## Replace the caller

1. Check the candidate's successful CI, standalone `undertow.yml` and
   manifest. Confirm both external calls use its full workflow SHA.
   The file at that path inside Undertow's own workflows is a legacy callee.
2. Replace the old trigger and any local callee in one reviewed change on
   the default branch. Keep one `.github/workflows/undertow.yml`. Check
   [requirements overrides](pull-requests.md#upgrade-or-roll-back) before
   changing dependency selection. Do not run two review jobs in parallel.
3. Check the three internal PR events (opened, reopened and synchronize)
   and one manual dispatch with `skip` as default. The review call grants
   contents and Actions read plus pull requests write. The manual call
   grants Actions and pull requests read plus contents write. Verify the
   [actual job grants](../SECURITY.md#planned-github-actions-permissions)
   in the run. Only the writer can change the branch.
4. Start a fresh PR branch with the same caller. Change a typed payment
   threshold from `>= 100` to `> 100`. Check for one comparison, two
   matching controls and one current advisory comment. Check the attempt,
   head and finding before [choosing](pull-requests.md#select-one-finding).
   Inspect the one-file commit and project CI separately.

## Restore the previous version

Restore the saved files and permissions together through normal review.
Compare the entire caller with the saved version, including both pins and
triggers. Start a fresh comparison on the restored pair. Check the comment,
artifact types and effective permissions against the original run. A previous
reference or a rerun cannot authorize a new commit. Inspect any pending or
uncertain writes before proceeding. Changing workflows leaves existing
test commits and past evidence intact.

## Tested transition

15 December 2026 · [Hosted evidence](plans/23-hosted-evidence.json) ·
[Assessment](../evaluation/release-validation-2026-12-15.md)

One trusted draft PR exercised all three stages on a disposable target.
For each change the maintainer replaced the entire caller on the target,
then merged that target into the PR branch. Only the fee change remained
in the comparison. The default branch kept the new caller. No manual
decision was requested on the migration branches.

| Stage | Workflow SHA and caller SHA-256 | Observed result |
| --- | --- | --- |
| Previous | `17d7811dab5700572c585a149ead189273af16da` · `45c6c12fc2a3cc45bc33361148b77dae3ef601df3bf4869e81dd674caf78a209` | Preview warning. Review plus tests archive with verified base and head options. |
| Upgrade | `d298be5e9549b038e4cb4d0c8fb1b543705b411d` · `0932d40ac9aa5360b4b9f849b78b8b3dd1efc27ef48342de82228f98169cfa56` | Commit warning. Review archive alone. |
| Rollback | Previous file restored byte for byte | Preview warning and both verified options returned. Original target and PR Git trees restored at new commits. |

Both event handlers, default `skip`, review grants and review cancellation
stayed the same. The upgrade changed both pins, the choice warning and
manual contents permission from read to write. It removed caller-level
decision serialization. The new writer serializes by PR. On each head
GitHub ran one comparison and one independent project suite. Read-only
comparison and a separate PR publisher retained the same effective grants.
Two controls matched and the fee at 100 changed from 0 to 5 every time.
The same advisory comment was created, updated and updated again. Check
the head even when a finding ID recurs. The separate stale submission on
the base-preserving PR was refused without another write.
