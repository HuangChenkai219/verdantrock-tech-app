"""Documentation archive helpers. No business imports, network or database access.

`path TASK_ID --module MODULE` prints the canonical path for a new report.
Historical classification and copying require an explicitly reviewed manifest.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
from urllib.parse import unquote, urlsplit


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def category_for(task, module="unknown"):
    if task.upper().startswith("OSS-"):
        return "oss"
    if re.match(r"^D\d", task, re.I):
        return "d-series"
    if task.upper().startswith("DOC-"):
        return "platform"
    return {"leads": "lead-collection", "lead-collection": "lead-collection",
            "crm": "crm", "materials": "materials", "platform": "platform",
            "security": "platform", "documentation": "platform"}.get(module, "other")


def canonical_path(task, root, module="unknown"):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", task) or ".." in task:
        raise ValueError("Task ID must not contain paths")
    return Path(root)/"docs/acceptance"/category_for(task, module)/f"{task}_ACCEPTANCE_REPORT.md"


def document_kind(name, text):
    title = next((s.lstrip("# ") for s in text.splitlines() if s.startswith("# ")), "")
    if any(s in title for s in ("待审批", "申请草案", "实施计划", "实施设计", "验收矩阵", "验收规范", "管理规范", "验收计划")):
        return "technical"
    if any(s in title.lower() for s in ("证据索引", "evidence index")):
        return "evidence_index"
    if any(s in title for s in ("安全测试报告", "安全审查报告", "安全审计报告")):
        return "security"
    if "验收" in title and any(s in text for s in ("通过", "未通过", "FAIL", "BLOCKED", "READY_", "Pending", "未验收")):
        return "acceptance"
    if "测试报告" in title or "TEST_REPORT" in name:
        return "test"
    if "实施报告" in title or "IMPLEMENTATION_REPORT" in name:
        return "implementation"
    if "审计" in title or "AUDIT" in name:
        return "audit"
    if any(s in name for s in ("SECURITY_TEST_REPORT", "SECURITY_AUDIT_REPORT")):
        return "security"
    if "EVIDENCE_INDEX" in name:
        return "evidence_index"
    return "technical"


def is_acceptance_report(name,text):
    """Report content plus identity, excluding plans, norms and readiness guides."""
    title=next((s.lstrip('# ') for s in text.splitlines() if s.startswith('# ')),'')
    if any(s in title for s in ('验收计划','验收矩阵','验收规范','管理规范','归档规范','统一索引','验收环境准备','验收环境配置','验收清单','验收实施计划')):
        return False
    has_results=bool(re.search(r'日期|结论|实际|通过|未验收|状态|\b(?:Date|Result|Conclusion|Status)\s*[:：]|\b(?:PASS|FAIL|BLOCKED|NOT[ _]RUN)\b',text,re.I))
    if re.search(r'ACCEPTANCE',name,re.I) and not re.search(r'PLAN|MATRIX',name,re.I):
        return has_results
    if re.search(r'\bacceptance\s+report\b',title,re.I):
        return has_results
    return document_kind(name,text)=='acceptance'


def check_report_locations(root):
    """Scan every local MD (including evidence snapshots), excluding Git internals."""
    root=Path(root).resolve();violations=[];reports=[];unreadable=[];md_count=0
    try:
        listing=subprocess.run(['rg','--files','--hidden','--no-ignore','-g','*.md','-g','!.git/**'],
            cwd=root,capture_output=True,text=True,encoding='utf-8',check=False)
        if listing.returncode not in (0,1):raise RuntimeError(listing.stderr)
        paths=[root/rel for rel in listing.stdout.splitlines()]
    except FileNotFoundError:
        paths=[]
        for base,dirs,files in os.walk(root,followlinks=False):
            dirs[:]=[d for d in dirs if d!='.git' and not (Path(base)/d).is_symlink() and not (Path(base)/d).is_junction()]
            paths.extend(Path(base)/n for n in files if n.lower().endswith('.md'))
    declared=set();catalog=root/'docs/acceptance/catalog.json'
    if catalog.exists():
        for task in json.loads(catalog.read_text(encoding='utf-8'))['tasks']:
            if 'MISSING_SOURCE' not in task['archive_status']:
                declared.update(r['path'] for r in task['reports'])
    for path in paths:
        md_count+=1
        try:text=path.read_text(encoding='utf-8-sig')
        except UnicodeError:
            if re.search('ACCEPTANCE',path.name,re.I) and not re.search('PLAN|MATRIX',path.name,re.I):
                rel=path.relative_to(root).as_posix();unreadable.append(rel)
                if not path.is_relative_to(root/'docs/acceptance'):violations.append(rel)
            continue
        rel=path.relative_to(root).as_posix()
        if not is_acceptance_report(path.name,text) and rel not in declared:continue
        reports.append(rel)
        if not path.is_relative_to(root/'docs/acceptance'):violations.append(rel)
    return {'markdown_scanned':md_count,'acceptance_reports_found':reports,
            'outside_acceptance':violations,'unreadable_report_candidates':unreadable,
            'passed':not violations and not unreadable}


def extract_status(text):
    lines = text.splitlines()
    starts = [i for i,s in enumerate(lines) if re.match(r"^#{1,4} .*?(最终|总体|验收结论|统一结论|阶段结论|总判定)",s)]
    pools = [lines[i+1:i+14] for i in reversed(starts)] + [lines[:35]]
    for pool in pools:
        for line in pool:
            if re.search(r"部分通过|有限通过|有限制通过|PARTIAL", line, re.I):
                return "部分通过", line.strip()
            if re.search(r"整体.*?(FAIL|未通过)|结论.*?(FAIL|未通过)|\*\*未通过|^[-* ]*(FAIL|未通过)[（： :*]", line):
                return "失败", line.strip()
            if re.search(r"技术.*?通过|验收.*?通过|统一.*?通过|正式通过|\*\*PASS|结论.*?PASS", line):
                return "通过（限原报告范围）", line.strip()
            if re.search(r"READY_FOR_DESKTOP_SHELL|READY_PENDING_EXTERNAL_APPROVAL", line):
                return "就绪／待外部批准", line.strip()
    return "未明确统一结论（见原文）", "未从明确结论段自动提取；需逐份审阅"


# URL spans only; never rewrite narrative, headings or code fences.
def link_spans(text):
    fenced = False
    offset = 0
    for line in text.splitlines(keepends=True):
        if re.match(r"^\s*(```|~~~)", line):
            fenced = not fenced
            offset += len(line)
            continue
        if not fenced:
            code_spans=[m.span() for m in re.finditer(r"(`+).*?\1",line)]
            # Inline Markdown destinations, including angle-bracket-wrapped paths.
            for m in re.finditer(r"!?\[[^\]\n]*\]\(\s*(?:<(?P<angle>[^>\n]+)>|(?P<plain>[^\s)]+))(?:\s+[\"'][^\n]*?[\"'])?\s*\)", line):
                if any(a<=m.start()<b for a,b in code_spans):
                    continue
                group = "angle" if m.group("angle") is not None else "plain"
                yield offset+m.start(group), offset+m.end(group), m.group(group)
            m = re.match(r"^\s{0,3}\[[^\]]+\]:\s*(?:<(?P<angle>[^>]+)>|(?P<plain>\S+))", line)
            if m:
                group = "angle" if m.group("angle") is not None else "plain"
                yield offset+m.start(group), offset+m.end(group), m.group(group)
        offset += len(line)


def resolve_link(url, source, root):
    if not url or url.startswith("#") or re.match(r"^(https?|mailto|plugin|app|data|codex):",url,re.I):
        return None
    raw = unquote(url).replace("\\", "/")
    if raw.startswith("file://"):
        raw = raw[7:].lstrip("/")
    fragment = ""
    if "#" in raw:
        raw, fragment = raw.split("#",1)
        fragment = "#"+fragment
    suffix = re.search(r":\d+(?::\d+)?$",raw)
    line = suffix.group(0) if suffix else ""
    if suffix:
        raw = raw[:suffix.start()]
    if re.match(r"^/[A-Za-z]:/",raw):
        raw=raw[1:]
    if raw.startswith("/") and raw.split("/")[1] in {"leads","crm","materials","settings","workbench","dashboard"}:
        return None  # application route, not a file
    target=Path(raw)
    if not target.is_absolute():
        target=source.parent/target
    return target.resolve(), line+fragment


def relocate_links(data, old, new, root, mapping, only_mapped=False):
    text=data.decode("utf-8")
    patches=[]
    for start,end,url in link_spans(text):
        resolved=resolve_link(url,old,root)
        if resolved is None:
            continue
        target,suffix=resolved
        if only_mapped and str(target) not in mapping:
            continue
        if not target.exists():
            continue  # preserve and report pre-existing missing targets
        dest=mapping.get(str(target),target)
        new_url=Path(os.path.relpath(dest,new.parent)).as_posix()+suffix
        if new_url != url:
            patches.append({"start":start,"end":end,"old_url":url,"new_url":new_url})
    revised=text
    for p in reversed(patches):
        revised=revised[:p["start"]]+p["new_url"]+revised[p["end"]:]
    return revised.encode("utf-8"),patches


def undo_link_patches(data, patches):
    text=data.decode("utf-8")
    delta=0
    adjusted=[]
    for p in patches:
        adjusted.append((p["start"]+delta,p))
        delta+=len(p["new_url"])-len(p["old_url"])
    for start,p in reversed(adjusted):
        assert text[start:start+len(p["new_url"])]==p["new_url"]
        text=text[:start]+p["old_url"]+text[start+len(p["new_url"]):]
    return text.encode("utf-8")


def safe_copy(data, target):
    target=Path(target)
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if target.read_bytes()!=data:
            raise FileExistsError(f"Refusing to overwrite {target}")
        return "already_identical"
    with target.open("xb") as f:
        f.write(data)
    return "created"


def render_index(catalog, root):
    """Render only from reviewed documentary metadata, never infer PASS."""
    base=Path(root)/'docs/acceptance'
    lines=['# 正式验收报告统一索引','',
           '权威维护源为 [catalog.json](catalog.json)。先核对原报告，再更新目录源并生成本表；不得从测试数量推断总体通过。分类目录保存唯一正文；旧逻辑路径及原始摘要由获批准的文档迁移记录核验，不改变历史验收或生产授权状态。','',
           '同一任务的历史／最终报告在同一行分别列出；实施、测试、安全和 SBOM 不额外计作验收任务。未编号报告保留原标题身份，不补造历史编号。','',
           '| 任务编号 | 业务类别 | 验收结论 | 报告路径 | 归档状态 |',
           '| --- | --- | --- | --- | --- |']
    for task in catalog['tasks']:
        links=[];verdicts=[]
        for report in task['reports']:
            path=Path(root)/report['path']
            url=Path(os.path.relpath(path,base)).as_posix()
            links.append(f"[{path.name}](<{url}>)")
            verdicts.append(report['status'].replace('|','／'))
        lines.append('| '+' | '.join([task['task_id'],task['category'],'<br>'.join(verdicts),'<br>'.join(links),task['archive_status']])+' |')
    if catalog.get('documents'):
        lines.extend(['','## 任务报告与配套资料','',
            '此表包括实施、测试、安全、计划、调查、审查和交付资料；不增加独立验收任务或PASS。原有正式结论仍以上表及原文为准。','',
            '| 任务/来源 | 类别 | 文档角色 | 归档路径 |','| --- | --- | --- | --- |'])
        for doc in catalog['documents']:
            url=Path(os.path.relpath(Path(root)/doc['path'],base)).as_posix()
            lines.append('| '+' | '.join([doc['task_id'],doc['category'],doc['type'],f"[{Path(doc['path']).name}](<{url}>)"])+' |')
    lines.extend(['','## 清单与维护','',
      '- [完整新旧路径／摘要映射](platform/evidence/doc_archive_01/path-mapping.csv)（每个文件一行，含配套报告及 SBOM）。',
      '- [复制阶段历史记录](platform/evidence/doc_archive_01/archive-ledger.json)（是迁移前观察，不表示旧物理路径仍然存在）。',
      '- [已批准唯一正文迁移](platform/evidence/doc_archive_01/relocation-ledger.json)及[当前保护核验](platform/evidence/doc_archive_01/relocation-integrity.json)（原始摘要、引用与URL逆补丁；不提供业务权限）。',
      '- [全部 Markdown 盘点](platform/evidence/doc_archive_01/markdown-inventory.json)（包括排除的依赖、缓存和证据快照）。',
      '- [历史待补档清单](platform/evidence/doc_archive_01/missing-sources.json)；MISSING_SOURCE 不等于已归档完成。',
      '- [本次归档验收](platform/DOC-ARCHIVE-01_ACCEPTANCE_REPORT.md)。',
      '', 'OSS-01.2 保持部分通过；OSS-01.2-R1 保持部分通过，安全 FAIL、原生供应链 BLOCKED。D26.6.2 原 FAIL 与后续重新技术验收同时保留。', ''])
    return '\n'.join(lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["path","index","check-location"])
    parser.add_argument("task",nargs='?')
    parser.add_argument("--module",default="unknown")
    parser.add_argument("--summary",action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    if args.command=='path':
        if not args.task:parser.error('path requires TASK_ID')
        print(canonical_path(args.task,root,args.module))
    elif args.command=='index':
        catalog=json.loads((root/'docs/acceptance/catalog.json').read_text(encoding='utf-8'))
        (root/'docs/acceptance/INDEX.md').write_text(render_index(catalog,root),encoding='utf-8',newline='')
    else:
        result=check_report_locations(root)
        output=dict(result)
        if args.summary:output['acceptance_reports_found']=len(result['acceptance_reports_found'])
        print(json.dumps(output,ensure_ascii=False,indent=2))
        if not result['passed']:raise SystemExit(1)


if __name__=="__main__":
    main()
