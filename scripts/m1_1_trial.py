"""M1.1 four-stage offline preparation; Execute intentionally remains blocked."""
import argparse
import json
from pathlib import Path
import sqlite3

from verdantrock_leads.lead_collection import trial_preparation as trial
from verdantrock_leads.lead_collection.errors import LeadError

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT/'data/diagnostics/m1_1'


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['preflight', 'prepare', 'execute', 'verify'])
    args = parser.parse_args(argv)
    try:
        if Path.cwd().resolve() != ROOT:
            raise ValueError('project_working_directory_required')
        function = getattr(trial, args.stage)
        value = function(ROOT) if args.stage == 'preflight' else function(ROOT, DIRECTORY)
        # Individual candidate evidence is available via existing M1 CLI, not raw logs.
        if 'existing_data' in value:
            value['existing_data'].pop('candidates', None)
        if 'preflight' in value:
            value['preflight'].get('existing_data', {}).pop('candidates', None)
        if args.stage == 'prepare':
            value = {k: value[k] for k in ('stage', 'proposal_id', 'planning_only',
                'authorization_created', 'authorization_id', 'execution_id', 'actual_requests')}
        # Windows PowerShell may expose a legacy code page. JSON escapes preserve
        # the full attribution without printing failure or changing its value.
        print(json.dumps(value, ensure_ascii=True, indent=2))
        return 2 if args.stage == 'execute' or (args.stage == 'preflight'
            and value.get('offline_checks_passed') is False) or (args.stage == 'verify' and value.get('prepared')
            and (not value['plan_unchanged'] or not value['history_unchanged'])) else 0
    except (OSError, ValueError, TypeError, KeyError, sqlite3.DatabaseError, LeadError):
        print(json.dumps(dict(status='stopped', error_code='trial_preparation_or_integrity_failed',
            actual_requests=0, databases_modified=False)))
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
