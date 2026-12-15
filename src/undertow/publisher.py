"""Reconcile a current internal pull request on GitHub.com. No project imports."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import budget
from .feedback import digest, render, selectable
from .publication import LIMIT, decode, integer, preview, read_archive, read_plan, require

CALLER = ".github/workflows/undertow.yml"
MARK = re.compile(r"<!-- undertow-feedback-v1 ([1-9][0-9]*) ([1-9][0-9]*) ([1-9][0-9]*) -->\n")
BOT = {"login": "github-actions[bot]", "type": "Bot", "id": 41898282}


def sha(value):
    require(re.fullmatch("[a-f0-9]{40}", value) and value != "0" * 40)
    return value


def identifier(value):
    return integer(value, 1, 2**63 - 1)


def repository_name(value):
    require(re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", value) and value.split("/")[1] not in (".", ".."))
    return value


@dataclass
class Review:
    repo: str
    run: int
    attempt: int
    repository: int
    number: int
    target: str
    head: str
    api: object

    def __post_init__(self):
        repository_name(self.repo)
        identifier(self.run)
        identifier(self.attempt)
        identifier(self.number)
        identifier(self.repository)
        sha(self.target)
        sha(self.head)
        self.root = f"/repos/{self.repo}"
        self.issue = f"{self.root}/issues/{self.number}"
        self.link = f"https://github.com/{self.repo}/actions/runs/{self.run}"

    def check_repo(self, repo):
        require(repo["full_name"] == self.repo and identifier(repo["id"]) == self.repository)

    def check_pull(self, pull):
        require(pull["state"] == "open" and identifier(pull["number"]) == self.number)
        for side, revision in (("base", self.target), ("head", self.head)):
            self.check_repo(pull[side]["repo"])
            require(pull[side]["sha"] == revision)

    def get(self, route):
        return self.api("GET", self.root + route)

    def check_origin(self, job, run, attempt):
        self.check_repo(job["repository"])
        self.check_repo(job["head_repository"])
        require(job["event"] == "pull_request" and job["path"] == CALLER and identifier(job["id"]) == run
                and identifier(job["run_attempt"]) == attempt
                and self.number in [identifier(p["number"]) for p in job["pull_requests"]])
        return workflow_revision(job)

    def current(self, *, completed=False, branch=None):
        job = self.get(f"/actions/runs/{self.run}")
        self.check_origin(job, self.run, self.attempt)
        require(job["head_sha"] == self.head)
        if completed:
            require(job["status"] == "completed" and job["conclusion"] == "success")
        else:
            require(job["status"] == "in_progress")
        workflow = identifier(job["workflow_id"])
        runs = self.get(f"/actions/workflows/{workflow}/runs?event=pull_request&head_sha={self.head}&per_page=100")
        require(integer(runs["total_count"], 1, 100) == len(runs["workflow_runs"]))
        current, = [r for r in runs["workflow_runs"] if identifier(r["id"]) == self.run]
        require(identifier(current["run_attempt"]) == self.attempt
                and identifier(current["run_number"]) == identifier(job["run_number"]))
        for other in runs["workflow_runs"]:
            if identifier(other["run_number"]) > identifier(job["run_number"]):
                require(other["pull_requests"] and all(identifier(p["number"]) != self.number for p in other["pull_requests"]))
        pull = self.get(f"/pulls/{self.number}")
        self.check_pull(pull)
        if branch is not None:
            require(pull["head"]["ref"] == branch)
        return job


class Context(Review):
    def __init__(self, repo, run, attempt, event, api):
        require(event["action"] in ("opened", "reopened", "synchronize"))
        pull = event["pull_request"]
        super().__init__(repo, run, attempt, event["repository"]["id"], event["number"],
                         pull["base"]["sha"], pull["head"]["sha"], api)
        self.check_repo(event["repository"])
        self.check_pull(pull)


def receipt(identifier, attempt, body):
    return f"undertow-comment-{attempt}-{identifier}-{digest(body.encode())}"


def owned(ctx):
    matches = []
    unresolved = False
    checked = {}
    for page in range(1, 11):
        items = ctx.api("GET", f"{ctx.issue}/comments?per_page=50&page={page}")
        require(isinstance(items, list))
        for item in items:
            if not all((item.get("user") or {}).get(k) == v for k, v in BOT.items()):
                continue
            match = MARK.match(item["body"])
            if not match or int(match[1]) != ctx.number:
                continue
            require(item["issue_url"] == "https://api.github.com" + ctx.issue)
            run, attempt = identifier(int(match[2])), identifier(int(match[3]))
            if (run, attempt) not in checked:
                require(len(checked) < 10)
                source = ctx.get(f"/actions/runs/{run}/attempts/{attempt}")
                ctx.check_origin(source, run, attempt)
                jobs = ctx.get(f"/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100")
                require(jobs["total_count"] == len(jobs["jobs"]))
                checked[run, attempt] = {step["name"] for job in jobs["jobs"]
                                         if job["name"] == "review / publish" and job["run_id"] == run
                                         and job["run_attempt"] == attempt
                                         for step in job["steps"] if step["conclusion"] == "success"}
            name = receipt(identifier(item["id"]), attempt, item["body"])
            proofs = checked[run, attempt]
            if name in proofs:
                matches.append(item)
            elif any(key.startswith(f"undertow-comment-{attempt}-{item['id']}-") for key in proofs):
                raise ValueError("Modified comment")
            elif any(key.startswith(f"undertow-comment-{attempt}-") for key in proofs):
                continue  # A copy with a different comment ID.
            else:
                unresolved = True
        if len(items) < 50:
            break
    else:
        raise ValueError("Incomplete comment list")
    require(len(matches) <= 1 and not unresolved)
    return matches[0] if matches else None


def reconcile(ctx, text):
    """The workflow serializes this entire job, including the ownership step."""
    prior = owned(ctx)
    body = f"<!-- undertow-feedback-v1 {ctx.number} {ctx.run} {ctx.attempt} -->\n{text}"
    require(len(body.encode()) <= 60000)
    ctx.current()
    if prior:
        path = f"{ctx.root}/issues/comments/{prior['id']}"
        if not text:
            ctx.api("DELETE", path)
            return "cleared", ""
        if prior["body"] == body:
            return "current", ""
        item = ctx.api("PATCH", path, {"body": body})
        require(item["id"] == prior["id"])
    elif text:
        item = ctx.api("POST", ctx.issue + "/comments", {"body": body})
    else:
        return "quiet", ""
    require(item["body"] == body and item["issue_url"] == "https://api.github.com" + ctx.issue
            and all(item["user"].get(k) == v for k, v in BOT.items()))
    return ("updated" if prior else "created"), receipt(identifier(item["id"]), ctx.attempt, body)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read(request):
    with build_opener(NoRedirect()).open(request, timeout=budget.remaining(12)) as response:
        data = response.read(LIMIT + 1)
        budget.remaining(1)
        require(len(data) <= LIMIT)
        return data


def github(method, path, payload=None):
    require(os.getenv("GH_TOKEN"))
    if method != "GET":
        budget.remaining(1, reserve=60)
    request = Request("https://api.github.com" + path, method=method,
                      data=json.dumps(payload).encode() if payload else None,
                      headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                               "Content-Type": "application/json", "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28"})
    try:
        data = read(request)
    except HTTPError as error:
        if error.code != 302 or method != "GET" or not path.endswith("/zip"):
            raise
        url = error.headers["Location"]
        parsed = urlsplit(url)
        require(parsed.scheme == "https" and parsed.netloc.endswith(
            (".blob.core.windows.net", ".actions.githubusercontent.com")))
        return read(url)  # Never forward the token to storage.
    return decode(data) if data else None


def artifact(ctx, number, kind, checksum):
    info = ctx.get(f"/actions/artifacts/{identifier(number)}")
    source = info["workflow_run"]
    require(identifier(source["id"]) == ctx.run and identifier(source["repository_id"]) == ctx.repository
            and identifier(source["head_repository_id"]) == ctx.repository
            and source["head_sha"] == ctx.head and identifier(info["id"]) == number and info["expired"] is False
            and info["name"] == f"undertow-{kind}-{ctx.attempt}"
            and info["digest"] == "sha256:" + checksum)
    size = integer(info["size_in_bytes"], 1, LIMIT)
    data = ctx.get(f"/actions/artifacts/{number}/zip")
    require(len(data) == size and digest(data) == checksum)
    return data


def workflow_revision(job):
    path = "alpercandemir/undertow/.github/workflows/"
    refs = job["referenced_workflows"]
    require(len(refs) == 2)
    revisions = {sha(ref["sha"]) for ref in refs}
    revision, = revisions
    require({ref["path"] for ref in refs} == {path + name + ".yml@" + revision for name in ("adopt", "review")})
    return revision


def verify_workflow(revision, engine, *, name="review", fetch=read):
    # A workflow cannot contain its own commit ID. Compare the actual callee
    # with the template in the trusted code checkout, substituting only its pins.
    path = f".github/workflows/{name}.yml"
    template = Path(path).read_bytes()
    old, = set(re.findall(rb"ENGINE: ([a-f0-9]{40})", template))
    require(template.count(old) == (3 if name == "review" else 5))
    remote = fetch(f"https://raw.githubusercontent.com/alpercandemir/undertow/{revision}/{path}")
    require(remote == template.replace(old, sha(engine).encode()))


def publish(ctx, inputs, verify=verify_workflow):
    phase = "run and PR freshness"
    try:
        require(inputs['RESULT'] in ('success', 'failure'))
        job = ctx.current()
        phase = "workflow provenance"
        verify(workflow_revision(job), inputs["ENGINE"])
        phase = "merge base"
        pair = ctx.get(f"/compare/{ctx.target}...{ctx.head}?per_page=1")
        base = sha(pair["merge_base_commit"]["sha"])
        kind = inputs["KIND"]
        link = f"[Run evidence]({ctx.link}/attempts/{ctx.attempt})"
        if kind in ("setup", "review"):
            phase = "artifact provenance"
            number = identifier(int(inputs["ARTIFACT_ID"]))
            checksum = inputs["DIGEST"].removeprefix("sha256:")
            data = artifact(ctx, number, kind, checksum)
            phase = "evidence validation"
            if kind == "review" and inputs["RESULT"] == "success":
                index, reports = read_plan(read_archive(data), ctx.target, base, ctx.head, inputs["ENGINE"], decision=True)
                counts = Counter(f["evidence_id"] for r in reports for f in r["findings"])
                prefix = f"ut1.{ctx.number}.{ctx.run}.{ctx.attempt}.{number}.{checksum}."
                keys = {key: prefix + key for r in reports if r["kind"] in ("behavior", "javascript")
                        for f in r["findings"] if counts[key := f["evidence_id"]] == 1}
                link_form = f"https://github.com/{ctx.repo}/actions/workflows/undertow.yml"
                offer = keys and ctx.attempt == 1 and selectable(reports)
                text = render(reports, index["plan"], references=(link_form, keys) if offer else None)
            else:
                text = preview(data, kind, ctx.target, base, ctx.head, inputs["ENGINE"])
            link += f" · [Archive]({ctx.link}/artifacts/{number})"
        else:
            require(inputs["RESULT"] == "failure" and not inputs["ARTIFACT_ID"] and not inputs["DIGEST"])
            reason = {"invalid": "Invalid configuration. Check the target scenario and probe.",
                      "incomplete": "Review incomplete. Check history, tools and the failed step."}[kind]
            text = "### Undertow · Comparison unavailable\n\n" + reason + " Coverage unknown."
        if text:
            text += f"\n\nBase `{base[:10]}` · PR head `{ctx.head[:10]}` · {link}"
        phase = "comment ownership, freshness and write access"
        return reconcile(ctx, text)
    except Exception as error:
        code = f" (HTTP {error.code})" if isinstance(error, HTTPError) else ""
        print(f"Publication stopped during {phase}{code}.")
        # API errors can contain signed URLs, response content or project text.
        return "unavailable", ""


def main():
    try:
        require(os.environ["GITHUB_EVENT_NAME"] == "pull_request")
        event = decode(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        ctx = Context(os.environ["GITHUB_REPOSITORY"], int(os.environ["GITHUB_RUN_ID"]),
                      int(os.environ["GITHUB_RUN_ATTEMPT"]), event, github)
        with budget.invocation(840):
            status, proof = publish(ctx, os.environ)
    except Exception:
        status, proof = "unavailable", ""
    if status == "unavailable":
        print("::warning::PR publication unavailable. Check permissions, freshness and evidence.")
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        print(f"proof={proof}", file=stream)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as stream:
        print(f"### PR publication · {status}\n\nThe comparison result is independent of publication.", file=stream)
        if not proof and status == "unavailable":
            print("Check the current internal PR, run attempt, workflow pins, evidence and comment access.", file=stream)
