from pathlib import Path
import shutil

import pytest

from verdantrock_leads.b2b_sources.acra.automation_admission import profiles
from verdantrock_leads.b2b_sources.acra.collection_plan import load_catalog
from verdantrock_leads.worker.acra_standing import StandingScope


def test_data_registry_and_explicit_automation_admission_are_independent(tmp_path):
    config=Path('config')
    catalog=load_catalog(config)
    assert len(catalog.datasets)==27
    admitted=profiles(config)
    assert {dataset.shard for dataset,_ in admitted.values()}=={'A','C','Others'}
    with pytest.raises(ValueError,match='authorization_scope'):
        StandingScope(shards=['B'])
    shard=next(row for row in catalog.datasets if row.shard=='B')
    shutil.copyfile(config/'acra_batch_catalog.yaml',tmp_path/'acra_batch_catalog.yaml')
    text=(config/'acra_automation_admission.yaml').read_text(encoding='utf-8')
    target=tmp_path/'acra_automation_admission.yaml'
    target.write_text(text+f'  {shard.dataset_id}:\n    registration_date_type: Text\n',encoding='utf-8')
    assert profiles(tmp_path)[shard.dataset_id][0]==shard
    target.write_text(text+'  d_00000000000000000000000000000000:\n    registration_date_type: Text\n',encoding='utf-8')
    with pytest.raises(ValueError,match='unknown_acra_admission_dataset'):
        profiles(tmp_path)
