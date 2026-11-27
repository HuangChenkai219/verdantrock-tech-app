"""Reproduce the synthetic pair-ranking comparison from the repository root."""
from pathlib import Path
import hashlib
import json
import statistics
import subprocess
import sys
import time
import tracemalloc
import types

import rapidfuzz
from verdantrock_leads.lead_collection import cross_source

sys.path.insert(0, str(Path('tests').resolve()))
from test_oss_01_3_entity_matching import views


def main():
    out = Path(__file__).resolve().parent
    snapshot = json.loads((out / 'before.json').read_text(encoding='utf-8'))
    path = 'src/verdantrock_leads/lead_collection/cross_source.py'
    raw = subprocess.check_output(['git', 'show', f"{snapshot['head']}:{path}"])
    raw_hash = hashlib.sha256(raw).hexdigest()
    hashes = {raw_hash, hashlib.sha256(raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')).hexdigest()}
    assert snapshot['hashes'][path] in hashes
    legacy = types.ModuleType('verdantrock_leads.lead_collection._oss_legacy_baseline')
    legacy.__package__ = cross_source.__package__
    exec(compile(raw, path, 'exec'), legacy.__dict__)
    registration = ['map_api:registration']
    cases = [
        ('same_UEN', True, dict(left={'uen':'202612345A'}, right={'uen':'202612345A'}, extra=registration)),
        ('different_country_same_name', False, dict(country='MY')),
        ('explicit_translated_alias', True, dict(other='北星建材', place_fields={'alternate_name':'Northstar Materials Pte Ltd'}, extra=['map_api:alternate_name'])),
        ('unlicensed_translated_alias', False, dict(other='北星建材', place_fields={'alternate_name':'Northstar Materials Pte Ltd'})),
        ('spelling_difference', True, dict(other='Northstar Materails Pte Ltd')),
        ('legal_suffix_variant', True, {}),
        ('same_name_distinct_registration', True, dict(other='Northstar Materials Pte Ltd', left={'uen':'202612345A'}, right={'uen':'202612346B'}, extra=registration)),
        ('parent_subsidiary_distinct_registration', True, dict(other='Northstar Materials Group Pte Ltd', left={'uen':'202612345A'}, right={'uen':'202612346B'}, extra=registration)),
        ('factory_place_only', True, dict(other='Northstar Materials Pte Ltd')),
        ('incomplete_address', True, dict(other='Northstar Materials Pte Ltd', place_fields={'address':'Singapore'}, extra=['map_api:address'])),
        ('empty_names', False, dict(name='', other='')),
        ('unrelated', False, dict(other='Delta Logistics LLP')),
        ('unrelated_registration_collision_noise', False, dict(other='Delta Logistics LLP', left={'uen':'202612345A'}, right={'uen':'202612346B'}, extra=registration)),
        ('cross_provider_duplicate_candidate', True, dict(other='ＮＯＲＴＨＳＴＡＲ MATERIALS PTE. LTD.')),
        ('address_supported_name_variation', True, dict(other='Northstar Material Trading', place_fields={'address':'18 River Road Singapore 123456'}, extra=['map_api:address'])),
    ]
    dataset = [(name, expected, views(**case)) for name, expected, case in cases]
    results = {}
    for name, method in [('legacy', legacy.pair), ('new', cross_source.pair)]:
        outputs = [(case, wanted, method(*pair)) for case, wanted, pair in dataset]
        true_positive = sum(wanted and value is not None for _, wanted, value in outputs)
        false_positive = sum(not wanted and value is not None for _, wanted, value in outputs)
        samples = []
        for _ in range(5):
            start = time.perf_counter()
            for _ in range(500):
                for _, _, pair in dataset:
                    method(*pair)
            samples.append((time.perf_counter() - start) * 1000)
        tracemalloc.start()
        measured_output = [method(*pair) for _, _, pair in dataset]
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        results[name] = dict(
            true_positive=true_positive, false_positive=false_positive,
            recall=true_positive / sum(wanted for _, wanted, _ in dataset),
            accuracy=(true_positive + sum(not wanted for _, wanted, _ in dataset) - false_positive) / len(dataset),
            automatic_merges=sum(bool(x and x['automatic_merge']) for x in measured_output),
            median_ms_for_7500_pairs=statistics.median(samples), elapsed_samples_ms=samples,
            python_peak_bytes_one_batch=peak,
            cases=[dict(case=case, expected_review_candidate=wanted, suggested=value is not None,
                        status=value.get('status') if value else None, scores=value.get('scores') if value else None)
                   for case, wanted, value in outputs],
        )
    (out / 'synthetic-comparison.json').write_text(json.dumps(dict(
        rapidfuzz=rapidfuzz.__version__, legacy_commit=snapshot['head'], legacy_blob_sha256=raw_hash,
        dataset='synthetic pairs; target is review candidate, not same-entity labels',
        real_accuracy='NOT EVALUATED', results=results), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
