"""M1.3.2 staged CLI. Preflight is read-only; all real stages need NEW approval."""
import argparse
import json
from pathlib import Path

from m1_3_1_trial import read_model
from verdantrock_leads.multi_source.overture_controlled import TrialError
from verdantrock_leads.multi_source.overture_controlled.budget import ROOT
from verdantrock_leads.multi_source.overture_controlled.metadata import (
    MetadataCampaign,MetadataApproval,TechnicalAdmission,preflight,prepare,execute,verify)
from verdantrock_leads.multi_source.overture_controlled.trial import Admission


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    stages=parser.add_subparsers(dest='stage',required=True)
    p=stages.add_parser('preflight');p.add_argument('--output',type=Path)
    p=stages.add_parser('prepare');p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--approval',type=Path,required=True);p.add_argument('--confirm-new-authorization',action='store_true')
    p=stages.add_parser('execute');p.add_argument('--network-confirmed',action='store_true')
    modes=p.add_mutually_exclusive_group()
    modes.add_argument('--technical-admission',type=Path);modes.add_argument('--admission',type=Path)
    stages.add_parser('verify')
    args=parser.parse_args(argv)
    from verdantrock_leads.multi_source.types import ProviderError
    if args.stage == 'execute':raise ProviderError('worker_execution_required')
    try:
        if args.stage=='preflight':
            result=preflight()
            if args.output:
                with args.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
        elif args.stage=='prepare':
            if not args.confirm_new_authorization:raise TrialError('approval_required')
            approval=read_model(args.approval,MetadataApproval)
            if approval.synthetic:raise TrialError('approval_required')
            result=prepare(args.directory,approval)
        else:
            campaign=MetadataCampaign(ROOT/'data/leads.sqlite3')
            if campaign.approval.synthetic:raise TrialError('approval_required')
            result=verify(campaign) if args.stage=='verify' else execute(campaign,
                technical=read_model(args.technical_admission,TechnicalAdmission) if args.technical_admission else None,
                admission=read_model(args.admission,Admission) if args.admission else None,
                network_confirmed=args.network_confirmed)
        print(json.dumps(result,indent=2));return 0
    except TrialError as e:
        print(json.dumps(dict(stage=args.stage,error_code=e.code,automatic_retry=False)));return 2
    except Exception:
        print(json.dumps(dict(stage=args.stage,error_code='configuration_error',automatic_retry=False)));return 2


if __name__=='__main__':raise SystemExit(main())
