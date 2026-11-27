"""Bounded Overture trial lifecycle; defaults to offline preflight, never implicit HTTP."""
import argparse
import json
from pathlib import Path

from verdantrock_leads.multi_source.overture_controlled import TrialError
from verdantrock_leads.multi_source.overture_controlled.budget import Campaign,Approval,ROOT
from verdantrock_leads.multi_source.overture_controlled.trial import preflight,prepare,execute,verify,Admission


def read_model(path,model):
    with Path(path).open('rb') as stream:raw=stream.read(65537)
    if len(raw)>65536:raise TrialError('configuration_error')
    return model.model_validate_json(raw)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='stage',required=True)
    p=sub.add_parser('preflight');p.add_argument('--output',type=Path)
    p=sub.add_parser('prepare');p.add_argument('--directory',required=True,type=Path)
    p.add_argument('--approval',required=True,type=Path)
    p.add_argument('--confirm-new-authorization',action='store_true')
    p=sub.add_parser('execute');p.add_argument('--network-confirmed',action='store_true')
    p.add_argument('--admission',type=Path)
    sub.add_parser('verify')
    args=parser.parse_args(argv)
    from verdantrock_leads.multi_source.types import ProviderError
    if args.stage == 'execute':raise ProviderError('worker_execution_required')
    try:
        if args.stage=='preflight':
            result=preflight()
            if args.output:
                with args.output.open('x',encoding='utf8') as stream:json.dump(result,stream,indent=2,ensure_ascii=False)
        elif args.stage=='prepare':
            if not args.confirm_new_authorization:raise TrialError('approval_required')
            approval=read_model(args.approval,Approval)
            if approval.synthetic:raise TrialError('approval_required')
            result=prepare(args.directory,approval)
        else:
            campaign=Campaign(ROOT/'data/leads.sqlite3')
            if campaign.approval.synthetic:raise TrialError('approval_required')
            result=(verify(campaign) if args.stage=='verify' else execute(campaign,
                admission=read_model(args.admission,Admission) if args.admission else None,
                network_confirmed=args.network_confirmed))
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except TrialError as error:
        print(json.dumps(dict(error_code=error.code,stage=args.stage,automatic_retry=False)))
        return 2
    except Exception:
        print(json.dumps(dict(error_code='configuration_error',stage=args.stage,automatic_retry=False)))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
