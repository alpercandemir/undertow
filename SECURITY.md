# Security

## Current PR review

The [PR comparison](.github/workflows/review.yml) executes both revisions,
probes and any preparation code on a disposable runner. Enable it only where
all internal branches are trusted. A branch author can change the workflow.
A same-repository check excludes forks but cannot establish trust. Use
`contents: read`, no inherited secrets and no persisted checkout credentials.
Use synthetic cases. Review summaries, artifacts and generated tests for
sensitive data. The [caller](docs/examples/undertow-pr.yml) grants the reusable workflow
a maximum of contents read, Actions read and pull requests write. The
comparison job explicitly reduces its token to contents read.
The [manual call](.github/workflows/adopt.yml) can write contents.
Grant only Actions read, pull requests read and contents write on that call.
The verification job reduces contents to read. A wrong ref reaches a denial
without checkout. Skip ends after checking the dispatch and current authority.

[Selection](docs/architecture.md#isolated-verification) requires the writer's current
identity, matching caller and workflow pins, an open internal PR and the
original successful upload. Keep workflow inputs public. The read token is
scoped to the decision step and checkout credentials are never persisted.
A valid choice allows the verifier to prepare dependencies and run both
revisions on this read-only runner. Both revisions and all internal workflow
authors remain trusted. A compromised runner could misrepresent execution.

The [isolated writer](src/undertow/writer.py) uses a fresh hosted runner,
pinned Undertow code and standard library only. Never execute a consumer
checkout or artifact in this job. Only a selected verification with matching
proofs can add one new file. See [delivery and race limits](docs/architecture.md#isolated-verification).
A previous preview or a rerun cannot approve a write.

A test commit can leave several workflows awaiting approval. Inspect each
workflow and the exact commit before approving. Run project CI separately
when possible.

The [handoff check](docs/architecture.md#deadlines) reads
the first job start from GitHub before privileged checkout. Missing or late
handoffs cannot authorize work. Checkpoints remain on the read-only runner.
After a lost commit response only Git reads can be retried. An unverifiable
tree requires inspection.

### Local trial

`undertow try` runs your project's tests from both versions with your permissions.
Use it only on code you trust, including uncommitted work. That work is stored
in your local Git objects until Git cleans them up. A private file that Git does
not ignore is stored too, as it would be after `git add`. Each run gets a disposable copy, a temporary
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

### Advisory publisher

The [publisher](src/undertow/publisher.py) uses a fresh hosted runner.
It checks out the pinned Undertow code only. The consumer branch, its
packages, tests and project scripts never run there. Contents read is
needed to resolve the merge base, Actions read for evidence and job
provenance, and pull requests write for issue comments. GitHub grants
broader PR capabilities than the specific comment operations used here.
Protect workflow changes on all branches. Never grant contents write,
pass personal credentials or switch to a privileged target event.

The [publication protocol](docs/architecture.md#pr-feedback) uses provenance checks,
a bounded ZIP reader and a publisher step that binds a comment ID to its body.
A marker or checksum alone grants no authority. Missing records, conflicting
identities and uncertain API outcomes require inspection. Check the current
head and run before trusting feedback. The last freshness check and comment
mutation cannot be atomic. Anyone who can replace a trusted internal
workflow or execute arbitrary code on its runner remains a trust assumption.

Feedback hides command streams and HTTP bodies, escapes special characters
and bounds previews. This is not a general secret detector. Use only public
synthetic project names, case names, exceptions, input values and results.
Raw reports and selected verification artifacts remain available to artifact readers.
Treat even a short digest as identifying. Never supply secrets to either job.

Automatic discovery parses committed blobs with the engine's Python parser
and locked TypeScript compiler. Execution follows in the same read-only job.
Public evidence can include source paths, names, short comparison literals,
object keys, argument values, returned values and selected exceptions.
Generated tests can include probe source. Use only projects where these
values are safe for the audience of the Actions run. HTTP payloads and
command definitions remain behind digests. Inspect exclusions and remember
that a skipped target has no coverage.

### Dependency trust

Review manifest and lock changes on every trusted branch. The
[automatic setup](docs/pull-requests.md#project-dependencies) sends package
names and version requests to public registries. Do not use it with private
names, feeds or credentials. An unavailable private package name may also
exist on a public registry. Disabled setup scripts cannot protect against
code in an imported package. The disposable directories share a runner and
user account. They do not sandbox hostile code or prevent network access.

Only the read-only comparison and verification jobs install project dependencies. They use
separate installer homes and cache state, drop inherited installer settings
and omit raw installer output. Summaries can show public dependency names
and versions. Archives retain digests and selected results. Treat those
outputs as potentially identifying, even when the inputs are hashed.

## GitHub Actions permissions

The advisory comment and [selected test commit](docs/pull-requests.md#choose-a-test) require different grants.
Keep permissions at job scope. Deny unspecified access. A reusable workflow
can only [retain or reduce the caller's grant](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations).
Test the effective permissions in the consumer repository.

| Job | Access to grant when needed | Boundary |
| --- | --- | --- |
| PR comparison | Read repository contents | Run reviewed tools, dependencies, cases and project code on fresh runners. No write token. |
| Comment publication | Read run evidence and PR state, write PR comments | Use trusted publisher code alone. Validate the origin and current head. Escape and bound all rendered fields. |
| Manual selection and verification | Read run artifacts, repository and PR state | Check current authority and dispatch. Prepare both revisions and verify only one choice. |
| Commit selected test | Read proof and PR state, write repository contents | Fresh runner, trusted code only. Never install dependencies, check out or run the candidate here. |
| Release rehearsal | No publication permissions | The [rehearsal](.github/workflows/release.yml) checks the commit and artifact digest. Publication is disabled. |

Never pass secrets or writable credentials to project code. Treat PR content,
workflow inputs, generated test bytes and artifacts as untrusted data across
jobs. Check the originating repository, accepted workflow revision, event,
run attempt, PR, commit pair, scenario and selection. Reject malformed, stale,
unrelated or incomplete evidence. Avoid evaluating event fields as shell source.
See [GitHub's secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use).

The writer rechecks actor access and branch identity, verifies both proofs and
the exact file digest, and permits only a new regular test file in a supported
directory. Reject workflow files, unsafe paths, symlink parents, overwrites and
disallowed branches. Require an atomic expected-head match. Do not retry a
write until the previous outcome has been reconciled. No fallback credential
or branch protection bypass is allowed. If the writer cannot establish trust
in the proposed file, retain the report and refuse the commit.

## Historical source review and contributor tools

The older source-review engine reads Git objects as data. Its Action fetches candidate history into a temporary bare repository and runs its own code from a trusted revision. It gives the model bounded source context and accepts only references to regions supplied by the engine.

The default local analysis does not send source to a model provider. Setting `GEMINI_API_KEY` sends source excerpts and filenames to Google. Path filters and credential-pattern redaction have limited coverage. Use provider access consistent with your repository's data policy. [Gemini API terms](https://ai.google.dev/gemini-api/terms)

Opt-in [behavior replay](docs/behavior-replay.md) and pytest replay execute project code. Run them in a separate job on an ephemeral runner with read-only permissions and without secrets or persisted checkout credentials. Publish from a fresh same-repository PR job with comment permissions. Keep project checkout and runtime execution in the read-only job. Use trusted revisions for local replay. [GitHub's workflow security guidance](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)

[Local HTTP replay](docs/http-replay.md) runs preparation commands and foreground services with your permissions. Its client connects directly to a reserved IPv4 loopback listener, ignores proxy settings and rejects redirects. These restrictions apply only to the replay client. Project code can access files, start listeners, use the network and write outside temporary storage. Use a disposable runner with separate network restrictions, trusted tools and no credentials. Avoid shared databases. Use synthetic inputs and inspect selected response fields for private values, including reflected input. Case names, rules and selected observations can appear in reports. Hashes of low-entropy data can be guessed.

For [installed reviews](docs/installation.md), inspect generated probes, configuration, both commits and the tools on PATH. Use only evidence you trust. Report checksums cannot authenticate a replaced review. Keep .undertow/ out of commits. Commands, environment settings and HTTP request payloads are omitted from reports, but case names, Python and JavaScript inputs, command inputs, selected observations and generated tests can expose data. Use public fixtures. Check exported test source before adopting it.

Report security issues through the [repository's private vulnerability reporting page](https://github.com/alpercandemir/undertow/security/advisories/new).
