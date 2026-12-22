# Security

Undertow runs code. It does not sandbox it. Use it only with revisions, probes and tools you trust, and with synthetic inputs. Keep credentials out of the environment, because temporary directories do not stop project code from reading files, using the network or writing elsewhere.

Report security issues through the [repository's private vulnerability reporting page](https://github.com/alpercandemir/undertow/security/advisories/new).

## Local trial

`undertow try` runs your project's tests from both versions with your permissions.
Use it only on code you trust, including uncommitted work. That work is stored
in your local Git objects until Git cleans them up. A private file that Git does
not ignore is stored too, as it would be after `git add`. The only ignored file
that Undertow copies is a [version file](docs/architecture.md#generated-version-files)
that your build declares. Each run gets a disposable copy, a temporary
home directory and a small environment without your shell variables. This keeps
common credentials out of the tests but is not a sandbox. Tests that contact
real services will contact them again, up to eight times. Undertow also calls
some changed functions with inputs that no test used. It does this only after
a [static check](docs/architecture.md#inputs-close-to-observed-calls) finds no
side effects, and it runs a copy of the function without the rest of the
project. `undertow keep` runs the new test, and loads the test files next to it,
up to three more times in the same way. The saved report
contains values your tests used. It stays in `.undertow/`, which ignores itself
in Git when Undertow creates it.

## Local reviews

`undertow review`, `undertow export` and the [checkout scripts](docs/behavior-replay.md#checkout-scripts) run preparation commands, both revisions and generated tests with your permissions. Inspect the configuration, probe and both commits first, and use a disposable environment.

The [HTTP client](docs/http-replay.md) connects only to a loopback socket that Undertow opened, and it rejects redirects. The service itself has no such limit. Avoid shared databases.

Reports leave out commands, environment settings and HTTP payloads. They contain case names, inputs, selected results and generated tests. Hashes of guessable values can be guessed. Checksums detect a mismatch, but not a report that someone replaced completely. Keep `.undertow/` out of commits.

## Pull request workflow

The [`undertow try` workflow](docs/examples/undertow-try.yml) installs the project and runs its tests, all from the pull request. Its token can only read the repository's contents and is not saved in the checkout. It uses no secrets. This is why it can run for forks, where GitHub enforces the same limits even if the pull request edits the workflow.

- Use GitHub-hosted runners. On your own runner, a pull request could leave something behind.
- Do not add secrets, write permissions or `pull_request_target`. Code from the pull request could then use them.
- The summary shows arguments and results from your tests to everyone who can see the run.
- Undertow and uv are installed by version. For a reference that nobody can move, replace the Undertow tag with a commit SHA.

## Scenario review

Enable the older [review workflow](.github/workflows/review.yml) only where every internal branch is trusted. A branch author can change the workflow, and the check for the same repository excludes forks without establishing trust.

- **Comparison job.** Runs both revisions, probes and dependencies on a fresh runner with contents read, no inherited secrets and no saved checkout credentials.
- **[Publisher](src/undertow/publisher.py) job.** Runs on another fresh runner with pinned Undertow code only. It never checks out or runs the project. It [checks where the evidence came from](docs/architecture.md#pr-feedback), reads a bounded archive and updates one comment. A marker or checksum alone proves nothing.
- **Handoff.** The publisher reads the first job's start from GitHub before it checks anything out. A missing or late handoff publishes nothing.

Anyone who can replace a trusted workflow or run code on its runner can still mislead the publisher. The last freshness check and the comment update are not atomic, so compare the head shown in the comment.

Summaries, comments and artifacts can show source paths, names, literals, arguments, returned values and exception names. Comments escape special characters and leave out command output and HTTP bodies, but this is not a secret detector. Use only values that everyone who can see the run may see.

Callers pinned to an earlier commit may also have a manual job that can commit one test to a PR branch. The [archived guidance](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/SECURITY.md#current-pr-review) still applies to them. Remove that job and its `contents: write` grant when you [upgrade](docs/actions-migration.md).

### Dependency trust

Review manifest and lock changes on every trusted branch. The [automatic setup](docs/scenario-review.md#project-dependencies) sends package names and versions to public registries, so do not use it with private names, feeds or credentials. A private name that is unavailable may exist on a public registry. Setup scripts are disabled, but an imported package can still run code. Only the comparison job installs dependencies.

## GitHub Actions permissions

Grant permissions per job and deny the rest. A reusable workflow can only [keep or reduce the caller's grant](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations).

| Job | Grant | Boundary |
| --- | --- | --- |
| `undertow try` on a pull request | Contents read | Runs project code. No secrets, no write token. |
| Scenario comparison | Contents read | Runs project code. No write token. |
| Comment publication | Contents read, Actions read, pull requests write | Trusted publisher code alone. No job can write repository contents. |
| Release rehearsal | No publication permissions | The [rehearsal](.github/workflows/release.yml) checks the commit and artifact digest. Publication is disabled. |

GitHub's pull requests write covers more than comments, so protect workflow changes on every branch. Never grant contents write, pass secrets or personal credentials, or switch to a privileged target event. Treat PR content, workflow inputs and artifacts as untrusted across jobs, and do not evaluate event fields as shell source. See [GitHub's secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use).
