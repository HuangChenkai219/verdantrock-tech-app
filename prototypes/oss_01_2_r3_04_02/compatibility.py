"""Same new unit IDs on the existing isolated Arrow23 baseline, not production."""
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET
from sandbox import OUT,EVENTS,install
install()
import pyarrow as pa
import test_prototype

assert pa.__version__=='23.0.1'
assert 'env-baseline' in sys.prefix
suite=unittest.defaultTestLoader.loadTestsFromTestCase(test_prototype.PrototypeContract)
ids=[t.id() for t in suite]
result=unittest.TextTestRunner(verbosity=2).run(suite)
errors={t.id():message for t,message in result.failures+result.errors}
rows=[dict(id=f'UNIT-{i+1:02}',test=name,version=pa.__version__,status='FAIL' if name in errors else 'PASS',error=errors.get(name)) for i,name in enumerate(ids)]
p=OUT/'arrow23-compatibility.json'
assert not p.exists()
p.write_text(json.dumps(dict(cases=rows,python=sys.version,prefix=sys.prefix,guard_events=EVENTS,
    note='12 existing new-source unit IDs in another version; not 12 extra unique capabilities'),indent=2)+'\n',encoding='utf-8')
xml=ET.Element('testsuite',name='r30402-new-source-arrow23',tests=str(len(rows)),failures=str(len(errors)))
for row in rows:
    n=ET.SubElement(xml,'testcase',name=row['id'])
    if row['status']=='FAIL':ET.SubElement(n,'failure').text=row['error']
ET.ElementTree(xml).write(OUT/'arrow23-compatibility.xml',encoding='utf-8',xml_declaration=True)
raise SystemExit(0 if result.wasSuccessful() and not EVENTS else 1)
