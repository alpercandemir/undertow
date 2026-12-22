# See what a pull request changed

One workflow file runs [`undertow try`](installation.md#compare-through-your-own-tests) on every pull request and writes the result to the job summary. There is nothing to configure. It needs a Python project with pytest that runs on Python 3.12.

## Set up

1. Copy [undertow-try.yml](examples/undertow-try.yml) to `.github/workflows/undertow.yml`.
2. Open a pull request, then read **Checks → Undertow → Summary**.

The workflow can only read your repository. It uses no secrets, posts no comment and changes no branch, so it also works for pull requests from forks. Keep it on GitHub-hosted runners, because it runs code from the pull request. See the [security notes](../SECURITY.md#pull-request-workflow).

## Read the check

| Summary | Check | Meaning |
| --- | --- | --- |
| What this pull request changed | Pass | Both versions ran. The summary lists every [kind of difference](installation.md#compare-through-your-own-tests), or says that there is none. |
| Undertow could not compare this pull request | Fail | Nothing is known about the change. The summary shows the reason, or the log of the failed step does. |

A difference never fails the check, because Undertow cannot know whether you meant it. No difference covers only the calls that your tests make.

If only some tests could run, the check passes and the summary lists the others with the reason under **Tests that fail on both versions**. A long list there usually means that a dependency is missing.

The two versions are the base branch and the result of merging the pull request into it. GitHub creates that merge commit, so its ID in the summary is not the ID of your last commit. To keep a result as a test, check out the branch and run `undertow try` and [`undertow keep`](installation.md#keep-a-result-as-a-test) there.

## Dependencies

The install step covers the common layouts. It uses the first of these that fits, then every `requirements*.txt` in the root, then pytest.

| Project | What gets installed |
| --- | --- |
| `[project]` in `pyproject.toml` | All extras and dependency groups, from `uv.lock` if there is one |
| Poetry, `setup.py` or another build system | The project with its `dev`, `test` and `tests` extras |

We ran this step on Click, HTTPX, marshmallow, packaging, Requests and two versions of Rich. If your project needs something else, such as a system package, edit that one step.

- Both versions run with the dependencies of the merged version. A result that changes only because of a new library version is not shown.
- A private package index needs credentials, which this workflow does not have.
- A version file that hatch-vcs or setuptools-scm writes during the install step is [used for both versions](architecture.md#generated-version-files).
- Code that must be compiled is missing from the compared versions, so tests that need it fail on both and are listed.
- Each run of the tests may take ten minutes. Undertow runs them at least twice, and the affected ones up to eight times.

## Review scenarios instead

An [older review workflow](scenario-review.md) covers JavaScript, TypeScript, commands, HTTP services and inputs that you write yourself. It needs trusted branches and permission to comment. For Python projects with tests, use the workflow on this page. [Why](architecture.md#pull-requests)
