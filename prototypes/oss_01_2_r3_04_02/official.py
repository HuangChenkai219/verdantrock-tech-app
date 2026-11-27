"""Execute exact pinned upstream function ASTs, with local I/O resolution only.

No upstream CLI, STAC/retry/download, pyfiglet or GeoJSON imports execute.
The upstream source copies and full MIT text are retained in upstream/.
Functions are not rewritten by this loader; the B test still has upstream
strict bbox, full-column reads, default batching and exception semantics.
"""
import ast
import __future__
from dataclasses import dataclass
from pathlib import Path
import json
from types import ModuleType, SimpleNamespace
import sys
import typing
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq

SOURCE=Path(__file__).parent/'upstream/overturemaps'
CORE_NAMES={'_coerce_bbox','_prepare_query','_dataset_path','record_batch_reader',
            '_record_batch_reader_from_dataset','geoarrow_schema_adapter'}

def functions(path,names,namespace):
    tree=ast.parse(path.read_text('utf-8'))
    body=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
    body += [n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='type_theme_map' for t in n.targets)]
    assert {n.name for n in body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}==names
    exec(compile(ast.Module(body=body,type_ignores=[]),str(path),'exec',flags=__future__.annotations.compiler_flag),namespace)

def context():
    name='_r30402_official_selected'
    module=ModuleType(name)
    sys.modules[name]=module
    ns=module.__dict__
    ns.update(pa=pa,pc=pc,pq=pq,json=json,dataclass=dataclass,ds=ds,
              Optional=typing.Optional,Tuple=typing.Tuple,List=typing.List)
    functions(SOURCE/'models.py',{'BBox'},ns)
    functions(SOURCE/'core.py',CORE_NAMES,ns)
    functions(SOURCE/'writers.py',{'get_writer'},ns)
    return ns

def reader(dataset,*,bbox=None,release='2026-10-21.0',overture_type='division'):
    ns=context()
    expected=ns['_dataset_path'](overture_type,release)
    def resolver(path,**kwargs):
        if path!=expected:raise AssertionError('unexpected_upstream_path')
        return dataset
    def forbidden(*args,**kwargs):raise AssertionError('upstream_network_not_allowed')
    ns.update(ds=SimpleNamespace(Dataset=ds.Dataset,dataset=resolver),
              _s3_filesystem=lambda *args,**kwargs:None,
              get_latest_release=forbidden,_get_files_from_stac=forbidden,_type_schema=forbidden)
    return ns['record_batch_reader'](overture_type,bbox=bbox,release=release,stac=False)
