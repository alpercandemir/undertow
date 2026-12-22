# Undertow

Undertow compares the behavior callers observe across revisions. Reviewers decide which behavior to preserve.

## Language

**Revision** — One committed version of a project. The **base** is the reference revision and the **head** is the candidate.

**Snapshot** — A working copy of a **revision** prepared for a particular execution.

**Scenario** — A caller workflow under review, such as creating a request with query parameters.

**Case** — One specific input to a **scenario**. An empty dictionary and an omitted value are two different cases.

**Probe** — A reusable description of how to exercise a **scenario** and what to observe.

**Adapter** — The integration that makes a kind of **scenario** executable and identifies the operations available for it.

**Observation** — The outcome visible to the caller for one execution of a **case** on one **revision**. An application exception can be an observation. A broken test environment cannot.

**Observed call** — A call that a project's own test makes into its code, with the result the test received. Observing adds no calls of its own.

**Nearby input** — An input that no test used, made by changing one value of an **observed call**. Undertow tries it only in a function that a static check shows has no side effects.

**Kept test** — An ordinary test in the project that holds one side of a difference between **observed calls** or **nearby inputs**. It is saved only after **verification**.

**Replay** — Exercising the same **cases** on both **revisions** to collect **observations**.

**Comparison** — The assessment of one **case** across both **revisions**, including whether the observations were comparable.

**Comparable coverage** — The share of attempted **cases** for which a **comparison** established unchanged behavior or a confirmed difference. A count of zero attempts gives no coverage estimate.

**Finding** — A difference that repeats on each side and reproduces when the **case** runs alone. A finding may describe an intentional change.
_Avoid_ calling every finding a regression.

**Expectation** — The behavior a reviewer chooses to preserve for a **finding**.

**Verification** — Evidence that a test passes on the chosen **revision** and fails at the intended assertion with the recorded **observation** on the other revision.
