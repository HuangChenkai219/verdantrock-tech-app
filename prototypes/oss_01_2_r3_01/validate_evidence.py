"""Validate saved public observations; never import or mutate business services."""
from pathlib import Path
import argparse, json

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/oss/evidence/oss_01_2_r3/r3_01'
WHEEL = 'pyarrow-26.0.1-cp314-cp314-win_amd64.whl'
SHA = '492dc499097968e51cac46e03e0054c68dd3c5f39d75098343f5ad05ec79f7df'
COMMIT = '9e5d6978e9acf372cc989aaaf94e863fe8582c90'

def read(name):
    return json.loads((OUT / name).read_text(encoding='utf-8'))

def connector(name):
    return json.loads(read('connector-' + name + '.json')['result']['structuredContent']['content'])

def main():
    results = []
    def check(identifier, name, condition):
        results.append({'id': identifier, 'check': name, 'status': 'PASS' if condition else 'FAIL'})
    ref = read('tag-final-current-payload.json')
    outer = json.loads((ROOT / 'docs/oss/evidence/oss_01_2_r2/release-tag-dereferenced.json').read_text(encoding='utf-8'))
    inner = read('initial-0-payload.json')
    check('R301-C01', 'Typed nested tag chain resolves to Wheel git_id',
          ref['object']['type'] == 'tag' and ref['object']['sha'] == outer['sha']
          and outer['object']['type'] == 'tag' and outer['object']['sha'] == inner['sha']
          and inner['object'] == {'sha': COMMIT, 'type': 'commit', 'url': f'https://api.github.com/repos/apache/arrow/git/commits/{COMMIT}'})
    compare = read('compare-correct-ref.body')
    check('R301-C02', 'Correct compare is identical; wrong tag-as-commit returns 404',
          compare['status'] == 'identical' and compare['total_commits'] == 0
          and read('wrong-object-as-commit.http.json')['http_status'] == 404)
    pypi = next(x for x in read('pypi-exact-version.body')['urls'] if x['filename'] == WHEEL)
    release = read('release-metadata-payload.json')
    official = next(x for x in release['assets'] if x['name'] == WHEEL)
    crossbow = connector('crossbow-release')
    built = next(x for x in crossbow['assets'] if x['name'] == WHEEL)
    check('R301-C03', 'Exact filename/size/hash agree across PyPI, Arrow release and Crossbow asset',
          pypi['digests']['sha256'] == SHA and official['digest'] == built['digest'] == 'sha256:' + SHA
          and pypi['size'] == official['size'] == built['size'] == 29757743)
    workflow = (OUT / 'wheel-specific-workflow.txt').read_text(encoding='utf-8')
    check('R301-C04', 'Specific immutable workflow targets same RC, ABI and package version',
          all(x in workflow for x in ['ref: apache-arrow-26.0.1-rc1', 'PYTHON: "3.14"', 'PYTHON_ABI_TAG: "cp314"',
                                      'SETUPTOOLS_SCM_PRETEND_VERSION=26.0.1', 'runs-on: windows-2022']))
    run = connector('wheel-build-run'); jobs = connector('wheel-build-jobs')['jobs']
    check('R301-C05', 'Exact Crossbow run and build job succeeded',
          run['id'] == 41020409980 and run['head_sha'] == 'b65b1157e8cd8ca03a7889a2a7acb971d7df7e90'
          and run['conclusion'] == 'success' and len(jobs) == 1
          and jobs[0]['id'] == 123946205652 and jobs[0]['conclusion'] == 'success')
    publisher = read('release-jobs-public.body')['jobs']
    check('R301-C06', 'Final release publisher is distinct from Windows compilation',
          publisher[0]['name'] == 'Publish'
          and 'release_candidate_artifacts/*' in (OUT / 'release-workflow-public-decoded.txt').read_text(encoding='utf-8'))
    attestations = read('attestation-summary.json')
    check('R301-C07', 'Two exact-digest release statements are not SLSA build statements',
          attestations['count'] == 2 and all(x['predicate_type'] == 'https://in-toto.io/attestation/release/v0.2'
          and x['target_subject'][0]['digest']['sha256'] == SHA and x['not_crypto_verified_yet'] for x in attestations['bundles']))
    check('R301-C08', 'Unavailable proof endpoints preserve actual negative outcomes',
          read('pypi-file-provenance.http.json')['http_status'] == 404
          and read('wheel-build-log-public.http.json')['http_status'] == 403)
    old = json.loads((ROOT / 'docs/oss/evidence/oss_01_2_r2/fixed-runtime-build-info.json').read_text(encoding='utf-8'))
    check('R301-C09', 'Original build-info evidence contains the resolved commit', COMMIT in json.dumps(old))
    host = read('host-build-readiness.json')
    check('R301-C10', 'Host-readiness evidence does not claim an actual build',
          host['logical_cpu_count'] == 8 and host['compile_or_new_tool_installation'] == 'NOT RUN')
    summary = {'task': 'OSS-01.2-R3-01', 'kind': 'saved-evidence consistency checks, not functionality tests or signature validation',
               'unique_checks': len(results), 'pass': sum(r['status'] == 'PASS' for r in results),
               'fail': sum(r['status'] == 'FAIL' for r in results), 'results': results}
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='evidence-checks.json', choices=['evidence-checks.json', 'evidence-checks-retest.json'])
    destination = OUT / parser.parse_args().output
    if destination.exists(): raise FileExistsError(destination)
    destination.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
    raise SystemExit(bool(summary['fail']))

if __name__ == '__main__': main()
