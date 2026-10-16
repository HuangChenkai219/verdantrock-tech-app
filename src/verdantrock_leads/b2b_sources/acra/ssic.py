"""Explain declared codes; do not infer current factories or contacts."""
import re
import unicodedata
from .config import ACRAConfig


def normalized(value: str) -> str:
    return ' '.join(re.sub(r'[^\w]+',' ',unicodedata.normalize('NFKC',value).casefold()).split())


def assess_ssic(config: ACRAConfig, *, primary: tuple, secondary: tuple, version: str) -> dict:
    matches=[];conflicts=[]
    rules=config.ssic.versions.get(version,{})
    for side,(code,description) in [('primary',primary),('secondary',secondary)]:
        rule=rules.get(code)
        if not rule:continue
        text=normalized(description or '')
        if description and not all(normalized(anchor) in text for anchor in rule.anchors):
            conflicts.append(dict(side=side,code=code,reason='official_description_conflict'))
            continue
        matches.append(dict(side=side,code=code,industry=rule.industry,priority=rule.priority,role=rule.role,
            status=rule.status if description else 'description_missing',limitation=rule.limitation,
            confidence=0.75 if side=='primary' and description else 0.60 if description else 0.40))
    rank={'possible':0,'material_unconfirmed':1,'related_supplier':2,'description_missing':3}
    matches.sort(key=lambda m:(rank[m['status']],m['priority']))
    status=matches[0]['status'] if matches else 'description_conflict' if conflicts else 'version_unknown' if not rules else 'not_target'
    return dict(status=status,matches=matches,conflicts=conflicts,rule_version=config.ssic.rule_version,
        ssic_version=version,production_confirmation='unknown',factory_confirmation='unknown',
        independent_industry_confirmation='unknown',requires_review=bool(matches or conflicts or not rules))
