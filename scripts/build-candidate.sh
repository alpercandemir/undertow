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
  echo "Install undertow.yml under .github/workflows/ in place of the previous caller and copied job."
  echo "Discover supported changes automatically. Reviewed root scenarios are optional. Trusted internal PRs only. Review reads contents. The separate publisher needs Actions read and pull requests write."
  echo "Isolated project dependencies, Python 3.12.16 and optional Node 24.24.0 with the locked compiler."
  echo "Skip is safe. A fresh base or head choice can commit one verified test to the PR branch. Verification reads Actions, contents and pull requests. Only the isolated writer needs contents write. No release publication. Restore the previous files together to roll back."
  echo
  echo "### Changes since $previous"
  git log --format='- %h %s' "$previous..$GITHUB_SHA"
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
