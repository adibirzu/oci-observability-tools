# Handover

## 2026-12-13 Wave-2 E2E audit, OCD-640 / OCD-660 / OCD-840

Scope is this worktree only, based on `origin/main` at `6399c83`.
The initial branch was clean. No Collector deployment, runtime inventory, or synthetic
sender existed here; existing references described only the APM trace route.
No sibling configurations, private mappings, credentials, or cloud state were read.

Code-backed: `scripts/e2e_telemetry.py` builds unresolved Collector YAML with traces to
OraFuse/APM, logs to OraFuse/Log Analytics, and metrics to OraFuse. HTTP/gRPC, Basic/Bearer,
custom CA, and mTLS options use environment references and certificate verification.
APM uses the documented OTLP-compatible private traces path and dataKey header.
Log Analytics uses the custom OCI-authenticated `oracleobservability` logs exporter,
with explicit in-memory buffering and bounded retries. The operations compartment is
an explicit preflight input, not a fictitious exporter field or verified ownership claim.

Code-backed: the same helper serializes correlated synthetic OTLP trace/log/metric requests,
including a failed-login pattern and metric exemplar. It has no network send path.
`references/e2e-telemetry.md` records variables, version requirements, routes, queue-loss
tradeoff, receiver safety, offline usage, and the separate live acceptance procedure.

Design choices: one offline Python module owns both contracts, rather than a checked-in
YAML copy plus a second renderer. Implementation stayed with this dispatched worker;
subagents were forbidden. Build the Lever produced a rerunnable helper. Test Behavior,
Not Implementation shaped tests around exported routes, correlation, serialized CLI output,
and safe rejection of invalid runtime inputs.

Locally verified RED/GREEN evidence and final gates are appended below after execution.
Provider verified: none. Release accepted: none. No OCI writes, push, PR, merge, or deploy.
Runtime Collector validation and independent readback from all sinks remain unavailable.
The receiving coordinator must review the diff before any later delivery action, run
cross-family review before a PR, and obtain fresh authority for target-bound live tests.

Validation evidence, 2026-12-13:

- Initial focused RED: 1 collection error because `scripts.e2e_telemetry` did not exist;
  first implementation GREEN: 20 passed.
- Endpoint-validation RED: 3 failed, 28 passed; GREEN: 31 passed.
- Sampled-flags/auth-subject RED: 1 failed, 31 passed; GREEN: 32 passed.
- First complete suite: 1 failed, 95 passed because new official URLs were not registered;
  added source catalog entries and regenerated the documentation/ChatGPT catalog.
- Complete suite after correction: 97 passed, including wheel/sdist and isolated installed
  helper checks. Python 3.11.16, Ruff 0.14.10, Gitleaks 8.30.1.
- Generated-content checks, ShellCheck, Ruff, redaction scan, and `git diff --check` pass.
- The default OCI CLI Python environment has a broken `python -m ruff` binary lookup.
  The installed Ruff CLI passes. For the complete `make check`, a temporary
  `PYTHONUSERBASE` with `bin/ruff` symlinked to the existing Ruff binary repairs lookup
  without changing project gates, global packages, or creating a duplicate virtualenv.
- Gitleaks directory scan passed before staging. The required committed-range scan follows
  the local commit; its outcome is reported to the coordinator with the exact commit SHA.
- No installed Collector binary is available. Tests verify serialized JSON/YAML contracts,
  not protobuf decoding by a Collector, exporter startup, IAM, or provider ingestion.
- No subagents or external-model reviews were run. The optional `/deslop` plugin is not
  installed; the worker inspected the complete source and documentation diff locally.

Changed files: `scripts/e2e_telemetry.py`, `tests/test_e2e_telemetry.py`,
`references/e2e-telemetry.md`, `README.md`, `catalog/services.json`,
`chatgpt/knowledge/services.json`, `references/oracle-docs.md`, and this `HANDOVER.md`.
Next safe step: coordinator review, then separately approved target-bound runtime
Collector validation and correlated readback using the E2E reference's acceptance checklist.

Final gate result: complete `make check` passed with the temporary Ruff lookup above,
97 tests passed in that run, and the final redaction step passed. Correction to the
plugin note above: poteto-mode requests `/deslop` before committing; the plugin was
unavailable, so that workflow step could not run. Local diff inspection is not an
independent review and does not satisfy the later cross-family PR review gate.
