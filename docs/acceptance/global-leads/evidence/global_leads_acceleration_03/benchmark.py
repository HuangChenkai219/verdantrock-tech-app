"""Time the phase 02 direct path and phase 03 Worker on the phase 02 fixtures."""

from collections import Counter
import cProfile
import json
from pathlib import Path
import platform
import pstats
import runpy
from statistics import mean, median
import sys
from time import perf_counter_ns
import tracemalloc

from sqlalchemy.orm import Session

from verdantrock_leads.enrichment.config import EnrichmentConfig
from verdantrock_leads.enrichment.models import EnrichmentRun
from verdantrock_leads.enrichment.service import EnrichmentService
from verdantrock_leads.worker.runtime import Worker


ROOT = Path(__file__).resolve().parents[5]
PHASE_02 = ROOT / 'docs/acceptance/global-leads/evidence/global_leads_acceleration_02'
CASES = runpy.run_path(str(ROOT / 'tests/test_website_worker.py'))
HOME, ROBOTS, CONTACT = (CASES[key] for key in ('HOME', 'ROBOTS', 'CONTACT'))
FIXTURES = runpy.run_path(str(PHASE_02 / 'benchmark.py'))
ROBOTS_RESPONSE = (200, 'text/plain', b'User-agent: *\nDisallow:')
CONTACT_RESPONSE = (200, 'text/html', FIXTURES['CONTACT'].encode())


def measure(root, mode, sample, *, memory=False, profile=False):
    root.mkdir(parents=True, exist_ok=False)
    fixture = CASES['setup'].__wrapped__(root)
    prepare, engine, website_id, company_id = next(fixture)
    mime, body = sample
    responses = {ROBOTS: ROBOTS_RESPONSE, HOME: (200, mime, body), CONTACT: CONTACT_RESPONSE}
    calls = Counter()

    def send(url):
        calls[url] += 1
        return responses[url]

    profiler = cProfile.Profile() if profile else None
    try:
        if mode == 'worker':
            store, execution_id, provider, _ = prepare(responses=responses, requests=5)
            provider.send_fixture = send
            worker = Worker(store)
        if memory:
            tracemalloc.start()
        if profiler:
            profiler.enable()
        began = perf_counter_ns()
        if mode == 'worker':
            assert worker.run_once()
            assert store.run(execution_id)['status'] == 'completed'
        else:
            with Session(engine) as session, session.begin():
                metrics = EnrichmentService(session, EnrichmentConfig(min_interval_seconds=0)).run(
                    company_id, website_id=website_id, wire=send)
        elapsed_ms = (perf_counter_ns() - began) / 1e6
        if profiler:
            profiler.disable()
        peak = tracemalloc.get_traced_memory()[1] if memory else None
        if memory:
            tracemalloc.stop()
        usage = []
        if mode == 'worker':
            with Session(engine) as session:
                metrics = json.loads(session.get(EnrichmentRun, execution_id).metrics_json)
            usage = CASES['usage'](store, execution_id)
        result = {'elapsed_ms': round(elapsed_ms, 3), 'python_peak_bytes': peak, 'pages': metrics['pages'],
                  'statuses': [entry['status'] for entry in metrics['html_parsing']], 'fields': metrics['field_count'],
                  'fixture_gets': sum(calls.values()), 'duplicate_gets': sum(max(0, count-1) for count in calls.values()),
                  'ledger_requests': len(usage) if mode == 'worker' else None,
                  'cost_microusd': sum(cost for _, cost in usage) if mode == 'worker' else None}
        if profiler:
            rows = sorted(pstats.Stats(profiler).stats.items(), key=lambda item: item[1][3], reverse=True)
            result['cumulative_profile_top'] = [
                {'file': Path(file).name, 'line': line, 'function': name, 'calls': stat[1],
                 'total_ms': round(stat[2] * 1000, 2), 'cumulative_ms': round(stat[3] * 1000, 2)}
                for (file, line, name), stat in rows[:16]
            ]
        return result
    finally:
        fixture.close()


def main():
    evidence_file, cases_root = map(Path, sys.argv[1:])
    samples = FIXTURES['fixtures']()
    historical = json.loads((PHASE_02 / 'performance-and-quality.json').read_text(encoding='utf-8'))
    rounds = 3
    results = {name: {mode: {'rounds': []} for mode in ('direct', 'worker')} for name in samples}
    for epoch in range(rounds):
        for name, sample in samples.items():
            for mode in (('direct', 'worker') if epoch % 2 == 0 else ('worker', 'direct')):
                run = measure(cases_root / f'{epoch}-{name}-{mode}', mode, sample)
                results[name][mode]['rounds'].append(run)

    for name, sample in samples.items():
        for mode in ('direct', 'worker'):
            record = results[name][mode]
            record['median_ms'] = median(item['elapsed_ms'] for item in record['rounds'])
            record['memory_sample'] = measure(cases_root / f'memory-{name}-{mode}', mode, sample, memory=True)

    profile = measure(cases_root / 'profile-worker', 'worker', samples['flat_utf8'], profile=True)
    summary = {}
    for mode in ('direct', 'worker'):
        runs = [run for sample in results.values() for run in sample[mode]['rounds']]
        pages = sum(run['pages'] for run in runs)
        statuses = Counter(status for run in runs for status in run['statuses'])
        summary[mode] = {'mean_run_ms': round(mean(run['elapsed_ms'] for run in runs), 3),
                         'mean_ms_per_page': round(sum(run['elapsed_ms'] for run in runs) / pages, 3),
                         'pages': pages, 'parse_statuses': dict(statuses), 'fixture_gets': sum(run['fixture_gets'] for run in runs),
                         'duplicate_gets': sum(run['duplicate_gets'] for run in runs),
                         'max_python_peak_bytes': max(sample[mode]['memory_sample']['python_peak_bytes'] for sample in results.values()),
                         'ledger_requests': sum(run['ledger_requests'] or 0 for run in runs) if mode == 'worker' else None}
    evidence = {'python': platform.python_version(), 'platform': platform.system(), 'rounds': rounds,
                'html_bytes': {name: len(sample[1]) for name, sample in samples.items()},
                'historical_phase_02': {'median_ms_for_15_direct_runs': historical['results']['after']['median_ms'],
                                        'python_peak_bytes_for_five_direct_runs': historical['results']['after']['python_peak_bytes'],
                                        'method': 'In-memory SQLite with savepoints, historical host load.'},
                'method': ('Isolated file SQLite. Timed scopes include service and commit for direct, plus Worker claim, ledger, '
                           'control checks and durable checkpoint for Worker. Setup, profiling and tracemalloc are outside timing rounds.'),
                'summary': summary, 'samples': results, 'flat_worker_profile': profile}
    evidence_file.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='')


if __name__ == '__main__':
    main()
