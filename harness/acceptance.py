"""Evaluate scenario metrics against reviewed, machine-readable limits."""
import json
from pathlib import Path


def load_acceptance(path):
    """Load the per-scenario acceptance limits from a JSON file."""
    with open(path) as f:
        return json.load(f)


def _check_limit(metric, value, limit):
    passed = value is not None
    if passed and 'min' in limit:
        passed = value >= limit['min']
    if passed and 'max' in limit:
        passed = value <= limit['max']
    return {
        'metric': metric,
        'value': value,
        **limit,
        'passed': bool(passed),
    }


def evaluate_acceptance(metrics, limits_by_scenario):
    """
    Return pass/fail checks for the metrics' scenario.

    Scenarios without reviewed limits are reported as ``not_configured``.
    A missing or null metric fails a configured check so schema drift cannot
    silently turn a regression run green.
    """
    scenario = metrics.get('scenario')
    limits = limits_by_scenario.get(scenario)
    if limits is None:
        return {'status': 'not_configured', 'passed': None, 'checks': []}

    checks = []
    for metric, limit in limits.get('metrics', {}).items():
        checks.append(_check_limit(metric, metrics.get(metric), limit))

    for object_id, object_limits in limits.get('objects', {}).items():
        object_metrics = metrics.get('objects', {}).get(object_id, {})
        for metric, limit in object_limits.items():
            checks.append(_check_limit(
                f'objects.{object_id}.{metric}',
                object_metrics.get(metric), limit))

    passed = all(check['passed'] for check in checks)
    return {
        'status': 'pass' if passed else 'fail',
        'passed': passed,
        'checks': checks,
    }


DEFAULT_ACCEPTANCE_PATH = Path(__file__).with_name('acceptance.json')
