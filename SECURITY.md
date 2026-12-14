# Security

Undertow reviews Git objects as data. The GitHub Action fetches candidate history into a temporary bare repository and runs its own code from a trusted revision. It gives the model bounded source context and accepts only references to regions supplied by the engine.

The default local analysis does not send source to a model provider. Setting `GEMINI_API_KEY` sends source excerpts and filenames to Google. Path filters and credential-pattern redaction have limited coverage. Use provider access consistent with your repository's data policy. [Gemini API terms](https://ai.google.dev/gemini-api/terms)

Opt-in [behavior replay](docs/behavior-replay.md) and [pytest replay](docs/test-replay.md) execute project code. Run them in a separate job on an ephemeral runner with read-only permissions and without secrets or persisted checkout credentials. Publish from a fresh same-repository PR job with comment permissions. Keep project checkout and runtime execution in the read-only job. Use trusted revisions for local replay. [GitHub's workflow security guidance](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)

[Local HTTP replay](docs/http-replay.md) runs preparation commands and foreground services with your permissions. Its client connects directly to a reserved IPv4 loopback listener, ignores proxy settings and rejects redirects. These restrictions apply only to the replay client. Project code can access files, start listeners, use the network and write outside temporary storage. Use a disposable runner with separate network restrictions, trusted tools and no credentials. Avoid shared databases. Use synthetic inputs and inspect selected response fields for private values, including reflected input. Case names, rules and selected observations can appear in reports. Hashes of low-entropy data can be guessed.

For [installed reviews](docs/installation.md), inspect generated probes, configuration, both commits and the tools on PATH. Use only evidence you trust. Report checksums cannot authenticate a replaced review. Keep .undertow/ out of commits. Commands, environment settings and HTTP request payloads are omitted from reports, but case names, Python and JavaScript inputs, command inputs, selected observations and generated tests can expose data. Use public fixtures. Check exported test source before adopting it.

Report security issues through the [repository's private vulnerability reporting page](https://github.com/alpercandemir/undertow/security/advisories/new).
