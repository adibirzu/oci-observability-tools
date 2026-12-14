# Offline triple-sink E2E contract

Independent community tooling. No deployment, network sender, OCI SDK credential lookup,
or ingestion verification is included. C37, C43, and C2 are logical roles, not hostnames.
No inventory or sibling repository proves their runtime configuration.

## Routes and runtime requirements

| Signal received by C37 | Destinations | Contract |
| --- | --- | --- |
| Traces | C43 OraFuse and C2 OCI APM | OTLP to OraFuse; signal-specific OTLP/HTTP to APM |
| Logs | C43 OraFuse and OCI Log Analytics | OTLP to OraFuse; OCI-signed UploadOtlpLogs via custom exporter |
| Metrics | C43 OraFuse | OTLP; APM metric export is outside this contract |

The builder returns a Collector configuration dictionary. It keeps secrets as Collector
`${env:NAME}` references instead of interpolating the process environment. A static YAML
copy would duplicate the routing contract, so generate it with the offline helper.
The generator returns a dictionary of three OTLP ExportRequests, one per signal.

The Collector distribution must include `otlp`, `otlphttp`, `memory_limiter`, `batch`,
`basicauth` for Basic mode, and the custom `oracleobservability` exporter.
The [Oracle sample exporter](https://github.com/oracle-samples/otel-collector-exporter-oracleobservability)
documents exporter/Collector compatibility at version `v0.161.0`. It is not part of a
standard Collector distribution. This repository does not build or install it.
The generated Log Analytics exporter uses instance principal authentication, a bounded
retry window, and an explicit in-memory queue. Queued logs can be lost on restart.
An operator must choose and review durable storage before production use.

Receivers bind to `localhost` for offline/lab safety. Before exposing a receiver to remote
senders or containers, obtain deployment authority and configure ingress authentication,
TLS, and network restrictions. No receiver exposure change is made by this helper.
Exporter certificate verification stays enabled. There is no plaintext or skip-verify flag.

## Environment reference

| Variable | Required value |
| --- | --- |
| `ORAFUSE_ENDPOINT` | HTTPS base URL for HTTP; `host:port` for gRPC |
| `ORAFUSE_BEARER_TOKEN` | Bearer credential for default mode |
| `ORAFUSE_USERNAME`, `ORAFUSE_PASSWORD` | Both required with `--auth basic` |
| `ORAFUSE_CA_FILE` | Private CA file path with `--custom-ca` |
| `ORAFUSE_CERT_FILE`, `ORAFUSE_KEY_FILE` | Client certificate/key paths with `--mtls` |
| `APM_TRACES_ENDPOINT` | Complete HTTPS path `/20200101/opentelemetry/private/v1/traces` |
| `APM_PRIVATE_DATAKEY` | Private server data key, injected at runtime |
| `LA_NAMESPACE` | Target OCI Log Analytics namespace |
| `LA_LOG_GROUP_ID` | Target log group in the approved operations compartment |
| `LA_COMPARTMENT_ID` | Explicit operations-compartment binding for preflight only |

Do not put runtime values into repository files or diagnostics. Basic, Bearer, and mTLS
support in the builder does not establish that the C43 listener accepts those modes.
Preflight checks presence, transport, endpoint paths, and control characters. It does not
read CA/key files, validate OCI identifiers, test credentials, or resolve group ancestry.
`LA_COMPARTMENT_ID` is deliberately not emitted as an invented exporter option. Verify the
log group's actual compartment and the principal's region/tenancy/IAM access independently.
The running OCI instance's principal supplies signing and region configuration.

APM uses the [OTLP-compatible endpoint](https://docs.oracle.com/en-us/iaas/application-performance-monitoring/doc/configure-opentelemetry.html)
with a `dataKey` Authorization scheme. The older observations endpoint with query-string
keys remains a different contract. Do not mix its path or authentication with this builder.
Use [Upload OpenTelemetry Logs](https://docs.oracle.com/en-us/iaas/log-analytics/doc/upload-opentelemetry-logs.html)
for the Log Analytics ingestion contract. Generic unsigned OTLP export to that API is insufficient.

## Offline generation

These commands only print local configuration or synthetic JSON. Service documentation
for the APM and Log Analytics payload contracts is linked above.

```sh
python scripts/e2e_telemetry.py config
python scripts/e2e_telemetry.py config --protocol grpc --auth basic --custom-ca --mtls
python scripts/e2e_telemetry.py config --check-env
python scripts/e2e_telemetry.py payload
python scripts/e2e_telemetry.py payload --signal logs --service-name synthetic-login
```

Run `config --check-env` only in an already approved private runtime environment. Success
prints unresolved YAML, never environment values. Failure prints variable names only.
This check is not a cloud access or ownership receipt.

The default `payload` command produces one correlated bundle. Extract its `traces`, `logs`,
and `metrics` values as separate JSON requests for the HTTP receiver's `/v1/traces`,
`/v1/logs`, and `/v1/metrics` paths using `application/json`. The outer bundle itself is
not an OTLP request. Each invocation generates fresh identifiers, so do not combine
single-signal output from separate invocations when testing correlation.
A gRPC sender must encode these records using OTLP protobuf; this helper does not send.

Each bundle has a shared synthetic service resource, random trace/span identifiers,
an ERROR span, an ERROR failed-login log with `event.code=4625`, and a delta counter
with a linked exemplar. Timestamps are uint64 decimal strings; IDs use OTLP JSON hex.
This is a detection input pattern, not a claim that a particular Sigma/OCL rule fired.
The synthetic service-name prefix and bounded character set prevent accidental use of
production service names. They do not sanitize arbitrary tenant input supplied by a caller.

## Live acceptance still required

After separate authority for the exact targets and ingestion cost:

1. Verify the installed Collector/exporter versions and validate the generated config with
   that binary, including environment expansion, headers, TLS, and enabled extensions.
2. Verify C37 receiver exposure, C43 listener protocol/authentication, C2 APM domain/key,
   and the Log Analytics log group's actual operations-compartment ancestry and IAM access.
3. Send one correlated bundle to the approved C37 receiver. Inspect Collector failures,
   rejected records, queue/retry state, partial success responses, and ingestion lag.
4. Independently retrieve the same trace/service in OraFuse and APM, the same log trace/span
   IDs in OraFuse and Log Analytics, and the counter/exemplar in OraFuse. Check timestamps,
   resource attributes, counts, duplicates, and the installed detection rule's result.
5. Keep real identifiers, endpoints, keys, receipts, and query output private. A rendered
   config, HTTP success, fixture, or green offline suite does not establish live acceptance.
