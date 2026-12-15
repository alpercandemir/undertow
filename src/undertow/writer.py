"""A single conditional GitHub addition. Only pinned code and standard library imports."""

import base64
import hashlib
import os
from pathlib import Path
from urllib.parse import quote

from . import budget, decision, proposal
from .feedback import cell
from .publication import decode, hash_value, integer, read_archive, require, same
from .publisher import Review, artifact, github, identifier, read, sha

MUTATION = """mutation($input: CreateCommitOnBranchInput!) {
  createCommitOnBranch(input: $input) { commit { oid } }
}"""


def blob_id(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


class GitTree:
    """Inspect committed entries as data. Never materialize a consumer checkout."""

    def __init__(self, ctx, revision):
        self.ctx = ctx
        commit = ctx.get(f"/git/commits/{sha(revision)}")
        require(commit["sha"] == revision)
        self.commit = commit
        tree = sha(commit["tree"]["sha"])
        listing = ctx.get(f"/git/trees/{tree}?recursive=1")
        require(listing["sha"] == tree and listing["truncated"] is False)
        self.files = {}
        self.reads = 0
        for entry in listing["tree"]:
            if entry["type"] == "tree":
                continue
            path = Path(entry["path"])
            require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == entry["path"]
                    and path not in self.files)
            self.files[path] = entry["mode"].encode(), sha(entry["sha"]), entry.get("size")

    def read(self, path):
        self.reads += 1
        mode, oid, size = self.files[path]
        require(self.reads <= 40 and mode in (b"100644", b"100755"))
        integer(size, 0, 2**21)
        blob = self.ctx.get(f"/git/blobs/{oid}")
        require(blob["sha"] == oid and blob["encoding"] == "base64")
        data = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
        require(len(data) == size and blob_id(data) == oid)
        return data


def verified_upload(selected, env):
    ctx = selected.context
    binding = selected.binding
    run = binding["dispatch"]
    upload = identifier(int(env["PROOF_ID"]))
    checksum = hash_value(env["PROOF_DIGEST"].removeprefix("sha256:"))
    jobs = ctx.get(f"/actions/runs/{run}/attempts/1/jobs?per_page=100")
    require(identifier(jobs["total_count"]) == len(jobs["jobs"]) <= 100)
    job, = [item for item in jobs["jobs"] if item["name"] == "adopt / verify"]
    require(identifier(job["run_id"]) == run and identifier(job["run_attempt"]) == 1
            and job["head_sha"] == binding["default_tip"] and job["conclusion"] == "success")
    for name in ("Verify the selected test", "Save the test and proof"):
        step, = [s for s in job["steps"] if s["name"] == name]
        require(step["conclusion"] == "success")
    marker, = [s for s in job["steps"] if s["name"].startswith("undertow-proof-")]
    prefix = f"undertow-proof-1-{upload}-"
    require(marker["conclusion"] == "success"
            and marker["name"] in (prefix + checksum, prefix + "sha256:" + checksum))
    origin = Review(ctx.repo, run, 1, ctx.repository, ctx.number, ctx.target, binding["default_tip"], ctx.api)
    files = read_archive(artifact(origin, upload, "proof", checksum), proposal=True)
    proof = decode(files["proof.json"])
    same(proof["binding"], binding)
    _, _, _, group, choice = proposal.reviewed(binding, selected.archive)
    data = files["test.txt"]
    proposal.check_proofs(group, choice, proof, data)
    before = GitTree(ctx, ctx.head)
    for tree in (before, GitTree(ctx, binding["base"])):
        require(proposal.placement(tree, group, choice) == proof["path"])
    return before, proof["path"], data, f"{origin.link}/artifacts/{upload}"


def tip(ctx, branch):
    state = ctx.get("/branches/" + quote(branch, safe=""))
    require(state["name"] == branch and state["protected"] is False)
    return sha(state["commit"]["sha"])


def reconcile(ctx, before, branch, message, path, data):
    """The response may be lost. Only the exact parent and one new blob count."""
    oid = tip(ctx, branch)
    require(oid != ctx.head)
    result = GitTree(ctx, oid)
    parent, = result.commit["parents"]
    require(parent["sha"] == ctx.head and result.commit["message"].rstrip("\n") == message)
    expected = before.files.copy()
    require(Path(path) not in expected)
    expected[Path(path)] = b"100644", blob_id(data), len(data)
    require(expected == result.files)
    return oid


def ci(ctx, oid):
    link = f"https://github.com/{ctx.repo}/pull/{ctx.number}/checks"
    state = "unknown"
    try:
        page = ctx.get(f"/actions/runs?head_sha={oid}&per_page=100")
        require(integer(page["total_count"], 0, 100) == len(page["workflow_runs"]))
        runs = []
        for run in page["workflow_runs"]:
            require(run["head_sha"] == oid)
            if run["path"] != decision.CALLER:
                runs.append(f"[Run {identifier(run['id'])}](https://github.com/{ctx.repo}/actions/runs/{run['id']}) "
                            + cell(run["conclusion"] or run["status"]))
        state = ", ".join(runs[:10]) or "no project Actions run observed yet"
    except Exception:
        pass
    return (f"[Project CI]({link}) · {state}. This snapshot is separate from two-sided verification. "
            "A token push may not start CI. Review any pending PR workflow before approving it.")


def deliver(env, api=github, fetch=read):
    code, body, selected = decision.decide(env, api, fetch)
    if not selected:
        return code, body
    ctx = selected.context
    binding = selected.binding
    branch = binding["branch"]
    phase = "verification upload, test bytes, proofs and path"
    try:
        before, path, data, link = verified_upload(selected, env)
        message = f"Protect {binding['choice']} behavior in {path} (Undertow {binding['dispatch']})"
        values = {"branch": {"repositoryNameWithOwner": ctx.repo, "branchName": branch},
                  "expectedHeadOid": ctx.head, "message": {"headline": message},
                  "fileChanges": {"additions": [{"path": path, "contents": base64.b64encode(data).decode()}]}}
        phase = "current decision, permissions, target and branch"
        # Bind a fresh read to the same decision even if a new review, changed
        # caller or permission loss raced the proof download.
        _, _, live = decision.decide(env, api, fetch)
        require(live is not None)
        same(live.binding, binding)
        require(tip(ctx, branch) == ctx.head)
        phase = "conditional commit or reconciliation"
        try:
            api("POST", "/graphql", {"query": MUTATION, "variables": {"input": values}})
        except Exception:
            pass  # A timeout is not a reason to send a second mutation.
        try:
            oid = reconcile(ctx, before, branch, message, path, data)
        except (TimeoutError, ConnectionError):
            # Only a transient read can be repeated. Never resubmit GraphQL.
            oid = reconcile(ctx, before, branch, message, path, data)
    except Exception:
        return 1, (f"### Test commit unconfirmed\n\nCheck {phase}. Inspect the branch and original comparison. "
                   "Do not retry an uncertain write. Any new choice requires a current review and fresh dispatch.")
    fix = ("\n\nKeeping base failed on the reviewed PR head. Please fix the implementation in a separate commit."
           if binding["choice"] == "base" else "")
    return 0, (f"### Added one test to PR #{ctx.number}\n\n[`{oid}`](https://github.com/{ctx.repo}/commit/{oid}) "
               f"· `{path}` · reconciled against Git · [Verification proof]({link})\n\n{ci(ctx, oid)}{fix}")


def main():
    with budget.invocation(840) as clock:
        code, summary = deliver(os.environ)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
        print(summary, file=stream)
        print(f"\nWriter elapsed including checks and reconciliation · {clock.elapsed()} s", file=stream)
    return code
