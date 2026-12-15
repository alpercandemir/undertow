# 0011 · Run review and verification in one PR job

**Superseded for future work** by [ADR 0012](0012-actions-lifecycle.md) and [ADR 0013](0013-test-adoption.md) on 2026-12-15. This record describes Session 14 in the current checkout. The successor generates only the selected test, after a decision, and isolates the commit in a separate job.

Accepted on 2026-12-15. Extends [saved review identity](0009-installed-review.md).

The [first PR workflow](../plans/13-pr-onboarding.md) made reviewers install
tools and reconstruct a local environment to verify a test. Move that work
into the same read-only job. A reusable workflow controls checkout, permissions,
runtime preparation, evidence upload and verification. The installed command
remains available for reproduction and development.

For every supported finding, verify each expectation separately against the
same receipt, full finding ID and commit pair. Preserve successful options
in separate folders. Choosing which behavior to adopt remains a review decision.
The job cannot push a change. It needs no write token or follow-up dispatch.

This costs two exports per supported finding. Save the report first so a timeout
during verification leaves comparison evidence. An unavailable test cannot
invalidate a reproduced difference. Keep verification gaps visible in the summary.
