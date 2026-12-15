"""Reconstruct one comparison in a fresh read-only Actions workspace."""

import os
from pathlib import Path
import sys
import tempfile

from . import budget, actions, evidence, planning, project, proposal, workflow
from .coordinator import verify_and_save
from .git import snapshots
from .preparation import digest
from .protocol import Adapter
from .publication import decode, encode, require, same


def reconstruct(binding, archive, work):
    index, files, selected, group, choice = proposal.reviewed(binding, archive)
    inputs = project.context(binding["head"])
    target, left, right = inputs
    plan, jobs = planning.make(inputs, work, project.reviewed(target))
    same(plan, index["plan"])
    for i, (settings, _) in enumerate(jobs):
        prefix = f"additional/{i}/" if i else ""
        receipt = decode(files[prefix + "review.json"])
        require(evidence.configuration_digest(settings) == receipt["configuration_sha256"])
    paths = {proposal.placement(tree, group, choice) for tree in (left, right)}
    path, = paths
    os.environ["REQUIREMENTS"] = binding["requirements"]
    require(actions.prepare(inputs, plan, jobs) is not None)
    runtimes = list(actions.environments(plan))
    for i, runtime in enumerate(runtimes):
        raw = files[(f"additional/{i}/" if i else "") + "environment.json"]
        original = decode(raw)
        current = decode((runtime / "environment.json").read_bytes())
        for side in ("base", "head"):
            current[side]["seconds"] = original[side]["seconds"]
        same(current, original)
        # Only timings may differ. Retain the reviewed bytes for receipt checks.
        (runtime / "environment.json").write_bytes(raw)
    os.environ["UNDERTOW_SETUP"] = str(runtimes[selected])
    config, folder = jobs[selected]
    prefix = f"additional/{selected}/" if selected else ""
    report = files[prefix + "report.json"]
    same(evidence.receipt(config, {}, report, plan["base"], plan["head"]), decode(files[prefix + "review.json"]))
    if "python" in config:
        probe, modules = workflow.probe_for(folder, config)
        command = workflow.python.probe_command(probe, modules)
        adapter = Adapter([*command, "--adopt"])
        scenario, = adapter.call("discover", revision=plan["head"])["suggestions"]
    else:
        command = workflow.javascript.WORKER
        adapter = Adapter([*command, "--adopt"])
        scenario = workflow.plan(config)
    evidence.validate(decode(report), scenario, plan["base"], plan["head"])
    return command, adapter, path, choice, group


def verify(root, work):
    binding = decode((root / "request.json").read_bytes())
    command, adapter, path, choice, group = reconstruct(binding, (root / "review.zip").read_bytes(), work)
    draft = adapter.call("generate", expectation=choice)["draft"]
    data = draft["source"].encode()
    proof = {"binding": binding, "path": path, "sha256": digest(data)}
    for name, runner in (("isolated", adapter), ("placement", Adapter([*command, "--adopt", "--placement", path]))):
        destination = work / name
        destination.mkdir()
        with snapshots(Path.cwd(), binding["base"], binding["head"]) as trees:
            result = verify_and_save(runner, trees, choice, draft, destination / "test.txt", include_proofs=True)
        require(result["verified"] and (destination / "test.txt").read_bytes() == data)
        proof[name] = result["proofs"]
    proposal.check_proofs(group, choice, proof, data)
    budget.remaining(1)
    stage = root / "proposal"
    stage.mkdir()
    (stage / "test.txt").write_bytes(data)
    (stage / "proof.json").write_bytes(encode(proof))
    return path, choice["side"]


def main():
    try:
        with budget.invocation() as clock, tempfile.TemporaryDirectory() as work:
            path, side = verify(actions.ROOT, Path(work))
    except Exception:
        actions.append("GITHUB_STEP_SUMMARY", "### Verification refused\n\nCheck the reviewed plan, dependencies, "
                       "public inputs, test layout and both outcomes. The original comparison remains available.")
        return 1
    actions.append("GITHUB_STEP_SUMMARY", f"### Verified `{path}`\n\nSelected **{side}** passed. "
                   "The opposite revision failed at the recorded assertion. Project CI is separate. "
                   f"Verification including reconstruction took {clock.elapsed()} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
