#!/usr/bin/env bash
# Run after CI and caller compatibility checks in a clean, full checkout.
set -euo pipefail
output=$1
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test -z "$(git status --porcelain)"
previous=$(git describe --tags --match 'v[0-9]*' --abbrev=0)
mkdir "$output"
python -Im build --outdir "$output"
# A commit cannot contain its own ID. Pin the distributed copy at build time.
sed -E "s/\.yml@[0-9a-f]{40}$/\.yml@$GITHUB_SHA/" docs/examples/undertow-pr.yml > "$output/undertow.yml"
test "$(grep -c "@$GITHUB_SHA$" "$output/undertow.yml")" = 2
{
  echo "## Undertow candidate $GITHUB_SHA (dry run)"
  echo
  version=$(python -Ic 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
  echo "Python package $version. No publication or stable approval."
  echo "Trusted internal PRs only. Real fork exclusion remains unverified."
  echo "Install the standalone undertow.yml from this build as .github/workflows/undertow.yml on the default branch."
  echo "Check both pins against the candidate SHA above. The source example may pin an earlier preview."
  echo
  echo "Use Ubuntu 24.04, Python 3.12.16 and public wheels. Native review and selected verification use Node 24.24.0 and TypeScript 5.9.3."
  echo "Review supported Python and JS/TS changes automatically. Reviewed target scenarios are optional. Command and HTTP are report-only."
  echo "Review reads contents. The separate publisher reads contents and Actions and needs pull requests write."
  echo "Automatic review generates zero tests. Skip leaves the branch unchanged. A fresh base or head choice can add one verified test."
  echo "Verification reads Actions, contents and pull requests. Only the isolated writer receives contents write, with Actions and pull requests read."
  echo "Check project CI separately. Approval or a separate run may be necessary. Keeping base may require an author fix."
  echo
  echo "Replace the previous trigger and copied job together. For rollback restore all saved files, pins and grants and request a fresh review."
  echo "[Compatibility and setup](https://github.com/alpercandemir/undertow/blob/$GITHUB_SHA/docs/pull-requests.md) · [Migration](https://github.com/alpercandemir/undertow/blob/$GITHUB_SHA/docs/actions-migration.md)"
  echo
  echo "### Changes since $previous"
  echo "[Changelog](https://github.com/alpercandemir/undertow/blob/$GITHUB_SHA/CHANGELOG.md) · [Full comparison](https://github.com/alpercandemir/undertow/compare/$previous...$GITHUB_SHA)"
} > "$output/NOTES.md"
cd "$output"
sha256sum *.whl *.tar.gz undertow.yml NOTES.md > SHA256SUMS
digest=$(sha256sum SHA256SUMS | cut -d' ' -f1)
echo "digest=$digest" >> "$GITHUB_OUTPUT"
{
  head -n 6 NOTES.md
  echo
  echo "Manifest SHA-256 · $digest"
  echo
  echo '~~~'
  cat SHA256SUMS
  echo '~~~'
} >> "$GITHUB_STEP_SUMMARY"
