# Changelog

## Unreleased

### GitHub Actions preview

- [One caller](docs/pull-requests.md) handles automatic reviews and optional test selection on trusted internal branches. It discovers supported Python, JavaScript and TypeScript changes and combines them with reviewed cases.
- Each commit uses its own supported dependencies. The summary reports setup failures, skipped targets and incomplete comparisons.
- A separate publisher updates one advisory comment. Automatic review produces evidence only.
- A repository writer can choose `base` or `head` for one current finding. After verification, a separate writer can add a single test to the PR branch. The default `skip` makes no change.

### Upgrading

Replace both workflow pins and review the [permission changes](docs/actions-migration.md) together. The manual call can now write repository contents. Existing review references cannot authorize a new write after migration.

See [published releases](https://github.com/alpercandemir/undertow/releases) for tagged versions.
