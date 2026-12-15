# Replay an HTTPX query change

An [HTTPX refactor](https://github.com/encode/httpx/pull/3364) changed no tests. The [existing suite passed on both commits](../../evaluation/benchmark.md#what-the-probes-added) in a retrospective run that excluded external network tests. Would you expect this request to keep `?a=1`?

```python
httpx.Request("GET", "https://example.invalid/?a=1", params={})
```

Our [probe](../../evaluation/probes/httpx_query_params.py) varied only `params`. Here’s the resulting path and query.

| `params` | Before the refactor | After the refactor |
| --- | --- | --- |
| `None` | `/?a=1` | `/?a=1` |
| **`{}`** | **`/?a=1`** | **`/`** |
| `{"page": "2"}` | `/?a=1&page=2` | `/?page=2` |

**An empty dictionary now clears the query.** We chose to keep that behavior. Undertow generated a [standalone pytest test](../../evaluation/results/httpx-query-params/test_undertow_regression.py) and [ran it on both commits](../../evaluation/results/httpx-query-params/verification.json). It failed before the refactor and passed after it. HTTPX later [added its own test for the same behavior](https://github.com/encode/httpx/pull/3440).

## Try it locally

Use a fresh [Undertow environment](../installation.md#install-for-your-project) without credentials. [Replay runs code from both commits](../../SECURITY.md). Install the HTTPX dependencies and check out the refactor. Its first parent is the version we want to compare.

```sh
python -m pip install 'httpcore==1.0.9' 'anyio==4.9.0'
demo=$(mktemp -d)
git clone --quiet --no-checkout https://github.com/encode/httpx.git "$demo/httpx"
cd "$demo/httpx"
git checkout --quiet --detach 3f76571d3429497c4ee4ecf5d8bc034b6f765957
```

Save this as `undertow.yml` in the HTTPX root. The module list tells Undertow which imports to check against each commit.

```yaml
version: 1
name: query
python:
  probe: ./undertow_probe.py
  modules: [httpx._models]
```

Save this as `undertow_probe.py` beside it. The probe builds a request and returns its URL without sending it. You can write it before you know which result to keep.

```python
"""Observe how request construction handles an existing query string."""

import httpx


CASES = {
    "Use the URL as supplied": None,
    "Empty query parameters": {},
    "Supply a replacement query": {"page": "2"},
}


def probe(params):
    request = httpx.Request("GET", "https://example.invalid/?a=1", params=params)
    return str(request.url)
```

Python replay normally stops at the first confirmed difference. Here `--max-findings 2` lets you see both. At the prompts, choose **`1`** for the empty dictionary, then **`head`** to keep the new behavior.

```sh
undertow doctor
undertow review --max-findings 2 --output .undertow/query
undertow export --evidence .undertow/query --expect ask --output .undertow/keep
```

Look for `base fail · head pass`. Open `.undertow/keep/test_undertow_regression.py` to see the assertion.
