"""Resolve one fresh manual choice using only GitHub reads."""

import base64
import hashlib
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone
import os
import re
from urllib.parse import quote

from . import budget
from .feedback import cell, outcome, row, selectable
from .publication import encode, read_archive, read_plan, require
from .publisher import (CALLER, Review, artifact, github, identifier, read, repository_name, sha,
                        verify_workflow, workflow_revision)

REFERENCE = re.compile(r"ut1\.([1-9][0-9]{0,18})\.([1-9][0-9]{0,18})\.([1-9][0-9]{0,18})\."
                       r"([1-9][0-9]{0,18})\.([a-f0-9]{64})\.([a-f0-9]{64})")


def selection(reports, key):
    require(selectable(reports))
    match, = [(i, report, finding) for i, report in enumerate(reports)
              for finding in report["findings"] if finding["evidence_id"] == key]
    i, report, finding = match
    require(report["kind"] in ("behavior", "javascript"))
    return i, report, finding


def summary(ctx, actor, branch, choice, index, match, upload):
    i, report, finding = match
    plan = index["plan"]
    group = plan["groups"][i]
    selected = finding[choice]
    if report["kind"] == "javascript":
        selected = selected["observation"]
    result = cell(outcome(report["kind"], selected))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    link = f"{ctx.link}/attempts/{ctx.attempt}"
    return (f"### Selected expectation · PR #{ctx.number}\n\n"
            f"{cell(actor)} · {now} · PR branch {cell(branch)} · **{choice}** {result}\n\n"
            "| Scenario · case | Input | Base | PR head |\n| --- | --- | --- | --- |\n"
            + row(i + 1, report, finding, group) + "\n\n"
            "Keeping base may require a fix on the PR. Verification and a guarded commit of one test "
            "to this PR branch follow only for this dispatch.\n\n"
            f"[Review {ctx.run} · attempt {ctx.attempt}]({link}) · "
            f"[Evidence {upload}]({ctx.link}/artifacts/{upload})\n\n"
            f"- Target `{ctx.target}`\n- Base `{plan['base']}`\n- Head `{ctx.head}`\n"
            f"- Plan `{index['plan_sha256']}`\n- Receipt `{index['receipt_sha256'][i]}`\n"
            f"- Finding `{finding['evidence_id']}`")


def authority(env, api, root):
    actor = env["GITHUB_ACTOR"]
    require(re.fullmatch("[a-zA-Z0-9-]{1,39}", actor) and actor == env["GITHUB_TRIGGERING_ACTOR"])
    access = api("GET", f"{root}/collaborators/{actor}/permission")
    require(access["permission"] in ("write", "admin") and access["user"]["login"] == actor
            and identifier(access["user"]["id"]) == int(env["GITHUB_ACTOR_ID"]))
    return actor


def default_branch(env, api, root):
    project = api("GET", root)
    branch = project["default_branch"]
    require(project["full_name"] == env["GITHUB_REPOSITORY"]
            and identifier(project["id"]) == int(env["GITHUB_REPOSITORY_ID"])
            and env["GITHUB_REF"] == f"refs/heads/{branch}")
    tip = api("GET", root + "/git/ref/heads/" + quote(branch, safe=""))
    require(tip["ref"] == env["GITHUB_REF"] and tip["object"]["sha"] == sha(env["GITHUB_SHA"]))
    return branch


def caller_settings(caller, revision):
    """Check the installed form, job grants and exact pin substitutions."""
    require(caller["encoding"] == "base64")
    data = base64.b64decode(caller["content"].replace("\n", ""), validate=True)
    require(hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == caller["sha"])
    template = Path("docs/examples/undertow-pr.yml").read_bytes()
    expected = re.sub(rb"(?m)@[0-9a-f]{40}$", b"@" + revision.encode(), template)
    legacy = re.search(rb"(?m)^    with: [{]requirements: ([a-zA-Z0-9_./-]+)[}]\n", data)
    if legacy:
        expected = expected.replace(b"  review:\n", b"  review:\n" + legacy[0])
    require(data == expected)
    return legacy[1].decode() if legacy else ""


def check_origin(ctx, env, branch, default, attempt, fetch):
    dispatch_id = identifier(int(env["GITHUB_RUN_ID"]))
    dispatch = ctx.get(f"/actions/runs/{dispatch_id}")
    ctx.check_repo(dispatch["repository"])
    ctx.check_repo(dispatch["head_repository"])
    require(identifier(dispatch["id"]) == dispatch_id and identifier(dispatch["run_attempt"]) == 1
            and dispatch["event"] == "workflow_dispatch" and dispatch["path"] == CALLER
            and dispatch["status"] == "in_progress" and dispatch["head_branch"] == default
            and dispatch["head_sha"] == env["GITHUB_SHA"])
    for key in ("actor", "triggering_actor"):
        require(identifier(dispatch[key]["id"]) == int(env["GITHUB_ACTOR_ID"])
                and dispatch[key]["login"] == env["GITHUB_ACTOR"])
    revision = workflow_revision(dispatch)
    for name in ("review", "adopt"):
        verify_workflow(revision, env["ENGINE"], name=name, fetch=fetch)
    # Both the consumer form and its PR copy must be the pinned caller.
    callers = [ctx.get(f"/contents/{CALLER}?ref={commit}") for commit in (dispatch["head_sha"], ctx.head)]
    require(all(c["type"] == "file" for c in callers) and sha(callers[0]["sha"]) == callers[1]["sha"])
    require(ctx.check_origin(attempt, ctx.run, ctx.attempt) == revision
            and attempt["status"] == "completed" and attempt["conclusion"] == "success"
            and attempt["head_sha"] == ctx.head and attempt["head_branch"] == branch
            and len(attempt["pull_requests"]) == 1
            and identifier(attempt["workflow_id"]) == identifier(dispatch["workflow_id"]))
    return caller_settings(callers[0], revision)


def current(ctx, attempt):
    run = ctx.current(completed=True, branch=attempt["head_branch"])
    require(len(run["pull_requests"]) == 1 and workflow_revision(run) == workflow_revision(attempt)
            and identifier(run["workflow_id"]) == attempt["workflow_id"]
            and identifier(run["run_number"]) == identifier(attempt["run_number"])
            and run["head_branch"] == attempt["head_branch"])


def check_upload(ctx, upload, checksum):
    jobs = ctx.get(f"/actions/runs/{ctx.run}/attempts/{ctx.attempt}/jobs?per_page=100")
    require(identifier(jobs["total_count"]) == len(jobs["jobs"]) <= 100)
    job, = [j for j in jobs["jobs"] if j["name"] == "review / review"]
    require(identifier(job["run_id"]) == ctx.run and identifier(job["run_attempt"]) == ctx.attempt
            and job["head_sha"] == ctx.head and job["conclusion"] == "success")
    save, = [step for step in job["steps"] if step["name"] == "Save the comparison and receipt"]
    proof, = [step for step in job["steps"] if step["name"].startswith("undertow-review-")]
    prefix = f"undertow-review-{ctx.attempt}-{upload}-"
    require(save["conclusion"] == proof["conclusion"] == "success"
            and proof["name"] in (prefix + checksum, prefix + "sha256:" + checksum))


@dataclass
class Selection:
    binding: dict
    archive: bytes
    context: Review


def decide(env, api=github, fetch=read):
    phase = "fresh manual dispatch on the default branch"
    help_link = ""
    try:
        repo = repository_name(env["GITHUB_REPOSITORY"])
        root = f"/repos/{repo}"
        help_link = f" [Open Undertow reviews](https://github.com/{repo}/actions/workflows/undertow.yml)."
        require(env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1")
        default = default_branch(env, api, root)
        phase = "current writer authority"
        actor = authority(env, api, root)
        phase = "choice (skip, base or head)"
        choice = env["CHOICE"]
        if choice == "skip":
            return 0, "### Skipped · No decision, test or branch change.", None
        require(choice in ("base", "head"))
        phase = "finding reference"
        ref = REFERENCE.fullmatch(env["FINDING"])
        require(ref)
        number, run, attempt, upload = (identifier(int(n)) for n in ref.groups()[:4])
        require(attempt == 1)
        phase = "current PR head"
        pull = api("GET", f"{root}/pulls/{number}")
        source = api("GET", f"{root}/actions/runs/{run}/attempts/{attempt}")
        require(pull["head"]["sha"] == source["head_sha"])
        ctx = Review(repo, run, attempt, int(env["GITHUB_REPOSITORY_ID"]), number,
                     pull["base"]["sha"], pull["head"]["sha"], api)
        ctx.check_pull(pull)
        branch = pull["head"]["ref"]
        require(isinstance(branch, str) and branch and branch != default and branch != pull["base"]["ref"])
        phase = "trusted workflow and review attempt"
        requirements = check_origin(ctx, env, branch, default, source, fetch)
        current(ctx, source)
        phase = "target and merge base"
        target_branch = pull["base"]["ref"]
        tip = ctx.get("/git/ref/heads/" + quote(target_branch, safe=""))
        require(tip["ref"] == "refs/heads/" + target_branch and tip["object"]["sha"] == ctx.target)
        pair = ctx.get(f"/compare/{ctx.target}...{ctx.head}?per_page=1")
        base = sha(pair["merge_base_commit"]["sha"])
        phase = "review artifact"
        check_upload(ctx, upload, ref[5])
        data = artifact(ctx, upload, "review", ref[5])
        phase = "ordered plan, settings and receipts"
        index, reports = read_plan(read_archive(data), ctx.target, base, ctx.head, env["ENGINE"], decision=True)
        phase = "one supported finding"
        match = selection(reports, ref[6])
        phase = "current PR head and attempt"
        current(ctx, source)
        phase = "default branch and writer authority"
        default_branch(env, api, root)
        authority(env, api, root)
        body = summary(ctx, actor, branch, choice, index, match, upload)
        require(len(body.encode()) <= 8192)
        binding = dict(repository=repo, repository_id=ctx.repository, pr=number, branch=branch,
                       target=ctx.target, target_branch=target_branch, base=base, head=ctx.head,
                       dispatch=int(env["GITHUB_RUN_ID"]), default_tip=env["GITHUB_SHA"],
                       actor=actor, actor_id=int(env["GITHUB_ACTOR_ID"]), engine=env["ENGINE"],
                       requirements=requirements, workflows=workflow_revision(source), reference=env["FINDING"], choice=choice,
                       plan=index["plan_sha256"], receipt=index["receipt_sha256"][match[0]])
        return 0, body, Selection(binding, data, ctx)
    except Exception:
        # Never expose API errors, signed links, submitted text or archive bytes.
        return 1, (f"### Decision refused\n\nCheck {phase}. Use a fresh dispatch with the latest "
                   f"review of the open PR. No decision recorded.{help_link}"), None


def main():
    with budget.invocation():
        code, body, selected = decide(os.environ)
    if selected:
        root = Path(os.environ["RUNNER_TEMP"])
        (root / "review.zip").write_bytes(selected.archive)
        (root / "request.json").write_bytes(encode(selected.binding))
        with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
            for field in ("pr", "target", "head"):
                print(f"{field}={selected.binding[field]}", file=stream)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
        print(body, file=stream)
    return code
