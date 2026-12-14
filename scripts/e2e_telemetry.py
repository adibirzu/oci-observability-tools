#!/usr/bin/env python3
"""Build private-runtime Collector contracts and synthetic OTLP JSON, without network I/O."""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import uuid
from collections.abc import Mapping
from urllib.parse import urlsplit

import yaml


def _options(protocol: str, auth: str) -> None:
    if protocol not in {'http', 'grpc'} or auth not in {'basic', 'bearer'}:
        raise ValueError('unsupported protocol or authentication mode')


def collector_config(
    *, protocol: str = 'http', auth: str = 'bearer', custom_ca: bool = False, mtls: bool = False,
) -> dict:
    """Return an unresolved config; environment secrets are never copied into output."""
    _options(protocol, auth)
    ora = 'otlphttp/orafuse' if protocol == 'http' else 'otlp/orafuse'
    tls = {'insecure': False, 'insecure_skip_verify': False}
    if custom_ca:
        tls['ca_file'] = '${env:ORAFUSE_CA_FILE}'
    if mtls:
        tls.update(cert_file='${env:ORAFUSE_CERT_FILE}', key_file='${env:ORAFUSE_KEY_FILE}')
    orafuse = {'endpoint': '${env:ORAFUSE_ENDPOINT}', 'tls': tls}
    extensions = {}
    if auth == 'basic':
        extensions['basicauth/orafuse'] = {'client_auth': {
            'username': '${env:ORAFUSE_USERNAME}', 'password': '${env:ORAFUSE_PASSWORD}'}}
        orafuse['auth'] = {'authenticator': 'basicauth/orafuse'}
    else:
        orafuse['headers'] = {'Authorization': 'Bearer ${env:ORAFUSE_BEARER_TOKEN}'}
    exporters = {
        ora: orafuse,
        'otlphttp/apm': {
            'traces_endpoint': '${env:APM_TRACES_ENDPOINT}',
            'headers': {'Authorization': 'dataKey ${env:APM_PRIVATE_DATAKEY}'},
            'tls': {'insecure': False, 'insecure_skip_verify': False},
        },
        'oracleobservability': {
            'auth_type': 'instance_principal',
            'namespace': '${env:LA_NAMESPACE}', 'log_group_id': '${env:LA_LOG_GROUP_ID}',
            'timeout': '10s',
            'sending_queue': {'enabled': True, 'storage': '', 'queue_size': 1000},
            'retry_on_failure': {'enabled': True, 'max_elapsed_time': '300s'},
        },
    }
    config = {
        'receivers': {'otlp': {'protocols': {
            'http': {'endpoint': 'localhost:4318'}, 'grpc': {'endpoint': 'localhost:4317'}}}},
        'processors': {'memory_limiter': {'check_interval': '1s', 'limit_mib': 128,
                                        'spike_limit_mib': 32},
                       'batch': {'timeout': '1s', 'send_batch_size': 128}},
        'exporters': exporters,
        'service': {'pipelines': {
            signal: {'receivers': ['otlp'], 'processors': ['memory_limiter', 'batch'],
                     'exporters': targets}
            for signal, targets in [('traces', [ora, 'otlphttp/apm']),
                                    ('logs', [ora, 'oracleobservability']), ('metrics', [ora])]
        }},
    }
    if extensions:
        config['extensions'] = extensions
        config['service']['extensions'] = list(extensions)
    return config


def validate_environment(
    env: Mapping[str, str], *, protocol: str = 'http', auth: str = 'bearer',
    custom_ca: bool = False, mtls: bool = False,
) -> None:
    """Check required runtime inputs offline; errors contain names only, never values.

    Compartment is a preflight binding, not a supported exporter configuration field.
    Caller must independently verify log-group ancestry and principal permissions.
    """
    _options(protocol, auth)
    required = ['ORAFUSE_ENDPOINT', 'APM_TRACES_ENDPOINT', 'APM_PRIVATE_DATAKEY',
                'LA_NAMESPACE', 'LA_LOG_GROUP_ID', 'LA_COMPARTMENT_ID']
    required += (['ORAFUSE_USERNAME', 'ORAFUSE_PASSWORD'] if auth == 'basic'
                 else ['ORAFUSE_BEARER_TOKEN'])
    if custom_ca:
        required += ['ORAFUSE_CA_FILE']
    if mtls:
        required += ['ORAFUSE_CERT_FILE', 'ORAFUSE_KEY_FILE']
    for name in required:
        value = env.get(name, '')
        if not value.strip() or any(char in value for char in '\r\n\x00'):
            raise ValueError(f'{name} is missing or invalid')
    for name in ['ORAFUSE_ENDPOINT', 'APM_TRACES_ENDPOINT']:
        value = env[name]
        try:
            grpc = name == 'ORAFUSE_ENDPOINT' and protocol == 'grpc'
            url = urlsplit('https://' + value if grpc else value)
            valid = (url.scheme == 'https' and url.hostname and not url.username
                     and not url.password and not url.query and not url.fragment
                     and not any(char.isspace() for char in value))
            port = url.port
            valid = valid and (port is None or 0 < port <= 65535)
            if grpc:
                valid = valid and url.port is not None and not url.path
            elif name == 'APM_TRACES_ENDPOINT':
                valid = valid and url.path.rstrip('/') == (
                    '/20200101/opentelemetry/private/v1/traces')
            else:
                valid = valid and url.path in {'', '/'}
            if not valid:
                raise ValueError
        except ValueError:
            raise ValueError(f'{name} has invalid transport or path') from None


def synthetic_payloads(*, service_name: str = 'synthetic-e2e', time_ns: int | None = None) -> dict:
    """Create one error span, failed-login log, and counter with a linked exemplar."""
    if not re.fullmatch(r'synthetic-[a-z0-9][a-z0-9-]{0,62}', service_name):
        raise ValueError('service_name must use a bounded synthetic- prefix')
    end = time.time_ns() if time_ns is None else time_ns
    if not isinstance(end, int) or isinstance(end, bool) or not 1_000_000 < end < 2**64:
        raise ValueError('time_ns must be a positive uint64 timestamp above 1ms')
    start = end - 1_000_000
    trace_id, span_id = uuid.uuid4().hex, uuid.uuid4().hex[:16]
    resource = {'attributes': [
        {'key': 'service.name', 'value': {'stringValue': service_name}},
        {'key': 'deployment.environment.name', 'value': {'stringValue': 'synthetic'}},
    ]}
    scope = {'name': 'oci-observability-tools.e2e', 'version': '1'}
    span = {'traceId': trace_id, 'spanId': span_id, 'name': 'synthetic.failed_login',
            'kind': 2, 'flags': 1, 'startTimeUnixNano': str(start), 'endTimeUnixNano': str(end),
            'status': {'code': 2, 'message': 'synthetic authentication failure'}}
    log = {'traceId': trace_id, 'spanId': span_id, 'flags': 1,
           'timeUnixNano': str(end), 'observedTimeUnixNano': str(end),
           'severityNumber': 17, 'severityText': 'ERROR',
           'body': {'stringValue': 'synthetic failed login: authentication failure'},
           'attributes': [{'key': 'user.name', 'value': {'stringValue': 'root'}},
                          {'key': 'event.code', 'value': {'stringValue': '4625'}},
                          {'key': 'event.outcome', 'value': {'stringValue': 'failure'}}]}
    point = {'startTimeUnixNano': str(start), 'timeUnixNano': str(end), 'asInt': '1',
             'exemplars': [{'timeUnixNano': str(end), 'asInt': '1',
                            'traceId': trace_id, 'spanId': span_id}]}
    metric = {'name': 'synthetic.auth.failures', 'unit': '{failure}',
              'sum': {'aggregationTemporality': 1, 'isMonotonic': True, 'dataPoints': [point]}}
    return {
        'traces': {'resourceSpans': [{'resource': resource, 'scopeSpans': [
            {'scope': scope, 'spans': [span]}]}]},
        'logs': {'resourceLogs': [{'resource': resource, 'scopeLogs': [
            {'scope': scope, 'logRecords': [log]}]}]},
        'metrics': {'resourceMetrics': [{'resource': resource, 'scopeMetrics': [
            {'scope': scope, 'metrics': [metric]}]}]},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    config = commands.add_parser('config', help='print unresolved Collector YAML only')
    config.add_argument('--protocol', choices=['http', 'grpc'], default='http')
    config.add_argument('--auth', choices=['basic', 'bearer'], default='bearer')
    config.add_argument('--custom-ca', action='store_true')
    config.add_argument('--mtls', action='store_true')
    config.add_argument('--check-env', action='store_true', help='check runtime inputs offline')
    payload = commands.add_parser('payload', help='print synthetic OTLP JSON; never send')
    payload.add_argument('--signal', choices=['traces', 'logs', 'metrics', 'all'], default='all')
    payload.add_argument('--service-name', default='synthetic-e2e')
    args = parser.parse_args()
    try:
        if args.command == 'config':
            options = {name: getattr(args, name)
                       for name in ['protocol', 'auth', 'custom_ca', 'mtls']}
            if args.check_env:
                validate_environment(os.environ, **options)
            print(yaml.safe_dump(collector_config(**options), sort_keys=False), end='')
        else:
            data = synthetic_payloads(service_name=args.service_name)
            print(json.dumps(data if args.signal == 'all' else data[args.signal], indent=2))
    except ValueError as error:
        parser.error(str(error))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
