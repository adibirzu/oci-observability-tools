"""Offline behavior contracts for C37 fan-out and synthetic OTLP serialization."""

import json
import subprocess
import sys

import pytest
import yaml

from scripts import e2e_telemetry as e2e


@pytest.mark.parametrize('protocol', ['http', 'grpc'])
@pytest.mark.parametrize('auth', ['basic', 'bearer'])
def test_triple_sink_routes_and_private_auth(protocol, auth):
    config = e2e.collector_config(protocol=protocol, auth=auth)
    config = yaml.safe_load(yaml.safe_dump(config))
    pipelines = config['service']['pipelines']
    ora = 'otlphttp/orafuse' if protocol == 'http' else 'otlp/orafuse'
    assert pipelines['traces']['exporters'] == [ora, 'otlphttp/apm']
    assert pipelines['logs']['exporters'] == [ora, 'oracleobservability']
    assert pipelines['metrics']['exporters'] == [ora]
    for pipeline in pipelines.values():
        assert pipeline['processors'] == ['memory_limiter', 'batch']
        assert all(name in config['exporters'] for name in pipeline['exporters'])
    exporter = config['exporters'][ora]
    assert exporter['tls'] == {'insecure': False, 'insecure_skip_verify': False}
    if auth == 'basic':
        assert exporter['auth'] == {'authenticator': 'basicauth/orafuse'}
        assert config['extensions']['basicauth/orafuse']['client_auth'] == {
            'username': '${env:ORAFUSE_USERNAME}', 'password': '${env:ORAFUSE_PASSWORD}'}
        assert 'basicauth/orafuse' in config['service']['extensions']
    else:
        assert exporter['headers']['Authorization'] == 'Bearer ${env:ORAFUSE_BEARER_TOKEN}'
    apm = config['exporters']['otlphttp/apm']
    assert apm['traces_endpoint'] == '${env:APM_TRACES_ENDPOINT}'
    assert apm['headers']['Authorization'] == 'dataKey ${env:APM_PRIVATE_DATAKEY}'
    la = config['exporters']['oracleobservability']
    assert la['namespace'] == '${env:LA_NAMESPACE}'
    assert la['log_group_id'] == '${env:LA_LOG_GROUP_ID}'
    assert la['auth_type'] == 'instance_principal'
    assert la['sending_queue']['storage'] == ''


def environment():
    return {'ORAFUSE_ENDPOINT': 'https://sink.example:4318', 'ORAFUSE_BEARER_TOKEN': 'synthetic',
                'APM_TRACES_ENDPOINT': 'https://sink.example/20200101/opentelemetry/private/v1/traces',
                'APM_PRIVATE_DATAKEY': 'synthetic', 'LA_NAMESPACE': '<LA_NAMESPACE>',
                'LA_LOG_GROUP_ID': '<LA_LOG_GROUP_OCID>',
                'LA_COMPARTMENT_ID': '<OPERATIONS_COMPARTMENT_OCID>'}


def test_env_preflight_no_network_and_no_secret_output():
    assert e2e.validate_environment(environment()) is None
    for name in environment():
        values = environment()
        values[name] = ''
        with pytest.raises(ValueError, match=name):
            e2e.validate_environment(values)


@pytest.mark.parametrize('endpoint', ['http://sink.example', 'https://u:p@example.com',
                                     'https://sink.example?dataKey=<SYNTHETIC>',
                                     'https://sink.example/v1/traces', 'not-a-url'])
def test_apm_wrong_scheme_path_or_credential_url_rejected(endpoint):
    values = environment()
    values['APM_TRACES_ENDPOINT'] = endpoint
    with pytest.raises(ValueError, match='APM_TRACES_ENDPOINT') as error:
        e2e.validate_environment(values)
    assert endpoint not in str(error.value)


def test_tls_options_and_grpc_preflight():
    config = e2e.collector_config(protocol='grpc', auth='basic', custom_ca=True, mtls=True)
    tls = config['exporters']['otlp/orafuse']['tls']
    assert tls['ca_file'] == '${env:ORAFUSE_CA_FILE}'
    assert tls['cert_file'] == '${env:ORAFUSE_CERT_FILE}'
    assert tls['key_file'] == '${env:ORAFUSE_KEY_FILE}'
    values = environment() | {'ORAFUSE_ENDPOINT': 'sink.example:4317',
                              'ORAFUSE_USERNAME': 'synthetic', 'ORAFUSE_PASSWORD': 'synthetic'}
    assert e2e.validate_environment(values, protocol='grpc', auth='basic') is None
    with pytest.raises(ValueError, match='ORAFUSE_CA_FILE'):
        e2e.validate_environment(values, protocol='grpc', auth='basic', custom_ca=True)


@pytest.mark.parametrize('options', [{'protocol': 'udp'}, {'auth': 'none'}])
def test_unknown_transport_or_auth_fails_closed(options):
    with pytest.raises(ValueError):
        e2e.collector_config(**options)


def test_correlated_otlp_requests_are_serializable():
    payloads = json.loads(json.dumps(e2e.synthetic_payloads(time_ns=1800000000000000000)))
    trace = payloads['traces']['resourceSpans'][0]
    log = payloads['logs']['resourceLogs'][0]
    metric = payloads['metrics']['resourceMetrics'][0]
    assert trace['resource'] == log['resource'] == metric['resource']
    assert trace['resource']['attributes'][0]['value']['stringValue'] == 'synthetic-e2e'
    span = trace['scopeSpans'][0]['spans'][0]
    record = log['scopeLogs'][0]['logRecords'][0]
    point = metric['scopeMetrics'][0]['metrics'][0]['sum']['dataPoints'][0]
    assert len(span['traceId']) == 32 and int(span['traceId'], 16) != 0
    assert len(span['spanId']) == 16 and int(span['spanId'], 16) != 0
    assert record['traceId'] == point['exemplars'][0]['traceId'] == span['traceId']
    assert record['spanId'] == point['exemplars'][0]['spanId'] == span['spanId']
    assert span['status']['code'] == 2
    assert record['severityNumber'] == 17
    assert 'failed login' in record['body']['stringValue']
    assert {'key': 'event.code', 'value': {'stringValue': '4625'}} in record['attributes']
    assert point['asInt'] == '1'
    assert record['timeUnixNano'] == span['endTimeUnixNano'] == point['timeUnixNano']
    assert int(span['endTimeUnixNano']) > int(span['startTimeUnixNano'])


@pytest.mark.parametrize('service', ['production', 'synthetic-<TENANT>', 'synthetic-\nsecret'])
def test_only_synthetic_service_names(service):
    with pytest.raises(ValueError):
        e2e.synthetic_payloads(service_name=service)


@pytest.mark.parametrize('signal,root', [('traces', 'resourceSpans'), ('logs', 'resourceLogs'),
                                        ('metrics', 'resourceMetrics')])
def test_cli_emits_individual_otlp_request(signal, root):
    result = subprocess.run([sys.executable, 'scripts/e2e_telemetry.py', 'payload',
                             '--signal', signal], capture_output=True, text=True, check=True)
    assert list(json.loads(result.stdout)) == [root]


@pytest.mark.parametrize('endpoint', ['https://sink.example:invalid',
                                     'https://sink.example:99999',
                                     'https://sink .example', 'https://sink.example/#fragment'])
def test_invalid_orafuse_endpoint_rejected_without_disclosure(endpoint):
    with pytest.raises(ValueError, match='ORAFUSE_ENDPOINT'):
        e2e.validate_environment(environment() | {'ORAFUSE_ENDPOINT': endpoint})


def test_cli_preflight_failure_has_no_runtime_secrets():
    result = subprocess.run([sys.executable, 'scripts/e2e_telemetry.py', 'config', '--check-env'],
                            env={'APM_PRIVATE_DATAKEY': 'synthetic-private-value'},
                            capture_output=True, text=True)
    assert result.returncode == 2
    assert not result.stdout
    assert 'synthetic-private-value' not in result.stderr


def test_config_never_substitutes_process_secrets(monkeypatch):
    monkeypatch.setenv('ORAFUSE_BEARER_TOKEN', 'synthetic-private-value')
    result = subprocess.run([sys.executable, 'scripts/e2e_telemetry.py', 'config'],
                            capture_output=True, text=True, check=True)
    assert 'synthetic-private-value' not in result.stdout
    assert '${env:ORAFUSE_BEARER_TOKEN}' in result.stdout


@pytest.mark.parametrize('timestamp', [-1, 0, True, 2**64, 'now'])
def test_invalid_timestamp_rejected(timestamp):
    with pytest.raises(ValueError):
        e2e.synthetic_payloads(time_ns=timestamp)


def test_sampled_trace_flags_and_synthetic_auth_subject():
    payload = e2e.synthetic_payloads()
    span = payload['traces']['resourceSpans'][0]['scopeSpans'][0]['spans'][0]
    log = payload['logs']['resourceLogs'][0]['scopeLogs'][0]['logRecords'][0]
    assert span['flags'] == log['flags'] == 1
    assert {'key': 'user.name', 'value': {'stringValue': 'root'}} in log['attributes']
