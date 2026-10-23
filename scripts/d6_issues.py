"""Build the D6 historical ledger once. Later decisions are edited in issues.json.

This does not change features.json or accept coverage signatures. Historical
occurrences stay distinct: repeated DI identifiers are not silent replacements.
"""
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'docs/d6/issues.json'

def build():
    if TARGET.exists():raise SystemExit('Existing D6 ledger preserved; review it in place.')
    sources=[ROOT/'DEFERRED_ISSUES_REGISTER.md',*sorted((ROOT/'desktop').glob('*OPEN_ISSUES.md')),
        *sorted((ROOT/'desktop').glob('*ACCEPTANCE.md'))]
    rows={}
    for path in sources:
        for number,line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
            if not (line.startswith('|') or re.match(r'^- DI-',line)):continue
            for identity in re.findall(r'\bDI-(?:C-)?\d{2,3}\b',line):
                item=rows.setdefault(identity,dict(id=identity,original_id=identity,history=[]))
                item['history'].append(dict(source=path.relative_to(ROOT).as_posix(),line=number,record=line))
    for identity,item in sorted(rows.items()):
        item.update(module='见原问题各次登记',implementation_class='needs_current_verification',status='UNRESOLVED',
            actual_cause='历史包含多次范围和状态，不能以最早记录或最后一行替代当前逐项审查。',
            impact='按原记录及当前功能目录核对；生产权限、许可和未知结果不能降级。',
            code_locations=[],repair_plan='复用当前Typed API/来源权利/Worker；本地可修直接实现，外部依赖独立待批。',
            close_conditions=['具备对应契约/入口及权限、异常或迁移证据','桌面业务关闭需独立原生证据；真实联网不得以离线代替'],
            evidence=[],remaining='本轮尚未逐项核验',scope='leads_or_shared_boundary')
    extra={
      'D6-ACRA-COMPAT':('ACRA目录/版本/Filtered Download/Datastore兼容性','src/verdantrock_leads/b2b_sources/acra','历史Filtered Download已成功；远端Datastore兼容性未知，禁止用未经授权请求修补证据。'),
      'D6-PROVIDER-CONTRACT':('统一Provider协议与离线失败分支','src/verdantrock_leads/lead_collection/provider_protocol.py','原来源协议分散，需要有版本/证据/预算的统一输入输出，不能混合来源权利。'),
      'D6-LEGACY-CONFIG':('旧规划与M3.1配置权威迁移','src/verdantrock_leads/search_planning/cli.py','旧CLI可写旧规则库，不能与已发布M3配置并存为第二套执行权威。'),
      'D6-MULTISOURCE-INGRESS':('多源Worker结果标准化入库','src/verdantrock_leads/worker/compiled_provider.py','纯预览和动态重放不等于标准化持久化；ODbL必须独立存储。'),
      'D6-ETEAMS':('E-teams映射与投递边界','src/verdantrock_leads/api/eteams_routes.py','当前源码未找到既有正式E-teams投递实现或合法连接；不能伪造发送或回执。'),
      'D6-CHINA-SOURCES':('高德与中国登记来源准入','config/providers.yaml','独立来源/国家/产品/字段/费用与使用权未完成准入，不作为已接通第二来源。'),
    }
    for identity,(module,location,cause) in extra.items():
        rows[identity]=dict(id=identity,original_id=None,history=[dict(source='user:D6',record=module)],module=module,
            implementation_class='needs_current_verification',status='UNRESOLVED',actual_cause=cause,impact=module,
            code_locations=[location],repair_plan='按D6对应组复用既有架构受控实现；外部依赖保留关闭。',
            close_conditions=['对应业务技术正向及失败分支证据','外部许可或数据依赖分别记录，不计业务完全通过'],evidence=[],remaining='待本轮证据',scope='leads')
    data=dict(schema_version=1,stage='D6',date='2026-10-21',authoritative_ledger='docs/d6/issues.json',
        rules='不删除旧登记；CLOSED需具体证据。READY_PENDING_EXTERNAL_APPROVAL不是实际联网/生产通过；范围外问题保留UNRESOLVED。',
        allowed_statuses=['CLOSED_IMPLEMENTED','CLOSED_REPLACED','READY_PENDING_EXTERNAL_APPROVAL','UNRESOLVED'],
        source_files=[p.relative_to(ROOT).as_posix() for p in sources],issues=[rows[k] for k in sorted(rows)])
    TARGET.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'issues':len(rows),'history_occurrences':sum(len(i['history']) for i in rows.values())}))

if __name__=='__main__':build()
