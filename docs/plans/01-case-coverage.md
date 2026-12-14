# Session 01 · Case outcomes and coverage

**Requires 00.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

UT-001 and UT-002 · [Vocabulary](../../GLOSSARY.md) · [Current worker behavior](../architecture.md) · [Core decision](../adr/0001-language-independent-core.md)

A reviewer should know exactly how much of a probe was compared. Start in `actions/behavior-replay/` with `run_cases.py` (unsupported outputs), `discover.py` (comparison and summary) and `review.py` (terminal). Use [the replay tests](../../tests/test_behavior_replay.py) and their temporary Git histories.

## First failing example

Run a named probe against two commits. The first case returns 1 on both sides. The second raises ValueError on base and TypeError on head. Today the result says no difference and gives no reason for the missing case. For this session require two attempted cases, one unchanged and one explicitly excluded because both sides raised. Session 02 will turn that exclusion into a comparison.

Use the existing `BehaviorReplayTests.replay` helper with a probe file outside the two commits, `probe=(probe_path, "checkout")` and the default module path. In a separate CLI test, create the same change on a `topic` branch off `main` and use `branch_review`. Start with this base module and replace only the exception class on head.

```python
def quote(value):
    if value < 0:
        raise ValueError("invalid quantity")
    return 1
```

The probe exercises the actual revision's module.

```python
from checkout import quote

CASES = {"normal": 1, "invalid": -1}

def probe(value):
    return quote(value)
```

## Work in order

1. Track each case in input order with its identity, disposition and reason. Preserve distinct names for duplicate input values. Count a case once for coverage regardless of retries and isolated confirmation.
2. Distinguish unchanged, confirmed difference, unsupported, unstable, unavailable and unconfirmed outcomes. Explain both-raised exclusions. Account separately for planned cases left unevaluated by a limit. Handle a failed batch without claiming every case ran.
3. Add coverage to the existing report with backward-compatible fields. Show counts, names or indexes and concise reasons in Markdown and the CLI. Distinguish partial coverage from a complete clean result even when a finding exists. Keep existing CLI status strings and exit behavior for consumers. Reserve changes to report versions for 03.
4. Render the actual input type in evidence. A generated float zero should display as `0.0`. Document the denominator and limitations in the local guide.

## Acceptance

- [ ] The mixed example exposes the excluded case in JSON, Markdown and terminal output. A stable case plus an unsupported result also gives 1 of 2 comparable.
- [ ] An unstable fixture has a reason. A valid null return stays distinct from an unsupported result. Zero attempted cases yield no percentage and an unavailable comparison.
- [ ] Counts reconcile with per-case dispositions, including a limited run. Existing single-finding and export tests pass.

Run the focused tests, full suite, examples and content checks in AGENTS.md. Inspect a real report pair. Leave isolation and multiple findings to 02 and 03.

## Handoff

Add dated evidence here when work begins.
