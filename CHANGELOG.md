# Changelog

## Unreleased

### Zero-input comparison

- `undertow try` runs your existing Python tests before and after your change and shows every result that differs, including those your tests do not notice. It includes uncommitted work and new files without changing your files, index, stash or branches. It needs no configuration, probe or function name. [How it works](docs/architecture.md#observed-calls)
- `undertow keep old 1` or `undertow keep new 1` saves one side of a finding as a normal pytest test, such as `assert fee(100) == 0`. The test must first pass on that commit and fail on the other with the recorded result. Methods and calls that need objects are refused. [Details](docs/installation.md#keep-a-result-as-a-test)
- `undertow try` also finds some changes at values your tests never use, such as `>=` becoming `>`. It tries inputs close to the recorded ones, only in changed functions that a static check shows have no side effects. Methods and functions that use imports are skipped. [How it stays safe](docs/architecture.md#inputs-close-to-observed-calls)
- Saved reports mark uncommitted work with `head.uncommitted`. A project without pytest gets one sentence that explains the fix.
- `undertow try` also names changed functions that no test reached and existing tests that stopped passing. It requires Python 3.12 or later and pytest in the project's environment.

### GitHub Actions preview

- [One caller](docs/pull-requests.md) handles automatic reviews and optional test selection on trusted internal branches. It discovers supported Python, JavaScript and TypeScript changes and combines them with reviewed cases.
- Each commit uses its own supported dependencies. The summary reports setup failures, skipped targets and incomplete comparisons.
- A separate publisher updates one advisory comment. Automatic review produces evidence only.
- A repository writer can choose `base` or `head` for one current finding. After verification, a separate writer can add a single test to the PR branch. The default `skip` makes no change.

### Removed

- The manual job that committed one test to a PR branch. Callers that pin an earlier commit keep it. Use `undertow keep` or `undertow export` to save a test locally. [Why](docs/architecture.md#what-we-removed)
- The v0.5 source review Action, the replay comment Action and earlier evaluation evidence. The tag `evaluation-archive-2026-12-22` keeps all of them.

### Upgrading

Replace both workflow pins and review the [permission changes](docs/actions-migration.md) together. The manual call can now write repository contents. Existing review references cannot authorize a new write after migration.

See [published releases](https://github.com/alpercandemir/undertow/releases) for tagged versions.
