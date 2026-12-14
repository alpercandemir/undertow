# 0008 · Pass a bound loopback listener to local services

Accepted on 2026-12-14. Extends [0001](0001-language-independent-core.md) and [0003](0003-project-configuration.md).

Reserving a free port, closing it and asking a service to bind it later would leave a gap. A different process could answer the readiness probe and receive the request fixture. A configurable origin would also put destination validation, DNS, proxy behavior and redirect handling on the evidence path.

Allocate a fresh IPv4 listener on 127.0.0.1 port zero per case. Keep it open in the worker through service cleanup. Pass its descriptor to the foreground service with `UNDERTOW_FD` and an empty fixture directory with `UNDERTOW_STATE`. Connect directly to that port. Accept restricted origin paths only. Reject redirects during readiness and execution. Use one prepared copy and process group per case, with a sequence of responses in a single v1 return. Apply explicit response rules before comparison.

## Consequences

Services must support inherited sockets or provide a small project entry point. The [order example](../../examples/http-replay/orders.py) adopts the descriptor. Project code can still contact external systems or start other listeners. Use trusted code and separate network controls. Discard service logs. Save hashes of requests and the launch definition alongside selected public observations. Reproduction requires the [reviewed configuration](../http-replay.md).

A separate program group supports cleanup between cases. Interrupting the checkout originally left the service running while the client removed its temporary files. The protocol client now signals the adapter first and allows up to 250 ms for unwinding before killing its group. The HTTP worker handles termination by unwinding the same cleanup scopes as a failed request. Abrupt termination and deliberately detached children remain outside this guarantee.
