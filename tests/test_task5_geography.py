import json
import pytest
from shapely.geometry import box,mapping


def test_geonames_country_import_reuses_source_id_and_is_not_boundary():
    from verdantrock_leads.search_planning.geography import parse_geonames
    from verdantrock_leads.search_planning.catalog import load_catalog
    c=load_catalog('config')
    row=['1732752','Johor Bahru','Johor Bahru','新山,Johor Baharu','1.4655','103.7578','P','PPLA','MY','','01','0102','','','858118','','','Asia/Kuala_Lumpur','2026-04-14']
    result=parse_geonames('\t'.join(row),'MY',c,max_areas=10)
    assert result['areas'][0]['source_id']=='geonames:1732752'
    assert result['areas'][0]['parent_id']==c.area('Johor','MY').id
    assert result['areas'][0].get('boundary') is None
    assert result['exhaustive_country_coverage'] is False


def test_geonames_limit_is_reported_and_wrong_country_skipped():
    from verdantrock_leads.search_planning.geography import parse_geonames
    from verdantrock_leads.search_planning.catalog import load_catalog
    row=['1','Town','Town','','1','103','P','PPLA','MY','','01','','','','100','','','UTC','2026-01-01']
    row2=list(row);row2[0]='2';row2[1]='Other'
    a=parse_geonames('\t'.join(row)+'\n'+'\t'.join(row2),'MY',load_catalog('config'),max_areas=1)
    assert a['truncated'] and len(a['areas'])==1
    assert all(alias.strip() for alias in a['areas'][0]['aliases'])


def test_official_github_lfs_boundary_host_is_allowed():
    from verdantrock_leads.search_planning.geography import HOSTS
    assert 'media.githubusercontent.com' in HOSTS


@pytest.mark.parametrize('license',['unknown','CC-BY-NC-4.0','All rights reserved'])
def test_boundary_license_must_be_explicitly_supported(tmp_path,license):
    from verdantrock_leads.search_planning.geography import attach_boundary
    from verdantrock_leads.search_planning.catalog import load_catalog
    c=load_catalog('config'); meta=metadata(license)
    with pytest.raises(ValueError,match='license'):
        attach_boundary(c.area('Singapore','SG'),meta,feature(),tmp_path)


def metadata(license='Open Data Commons Open Database License 1.0'):
    return dict(boundaryID='SGP-ADM0-real',boundaryISO='SGP',boundaryType='ADM0',boundaryYearRepresented='2016',
        boundaryLicense=license,sourceDataUpdateDate='2023',buildDate='2023',gjDownloadURL='https://raw.githubusercontent.com/wmgeolab/geoBoundaries/commit/SGP.geojson')


def feature():
    return {'type':'FeatureCollection','features':[{'type':'Feature','properties':{'shapeName':'Singapore','shapeID':'123'},'geometry':mapping(box(103,1,104,2))}]}


def test_boundary_verifies_checksum_bbox_and_administrative_identity(tmp_path):
    from verdantrock_leads.search_planning.geography import attach_boundary,load_boundary
    from verdantrock_leads.search_planning.catalog import load_catalog
    c=load_catalog('config');a=c.area('Singapore','SG')
    attach_boundary(a,metadata(),feature(),tmp_path)
    assert a.boundary.validated
    assert a.boundary.source_license=='Open Data Commons Open Database License 1.0'
    assert a.boundary.license=='ODbL-1.0'
    assert load_boundary(a).bbox==(103,1,104,2)
    wrong=metadata();wrong['boundaryISO']='MYS'
    with pytest.raises(ValueError,match='country'): attach_boundary(a,wrong,feature(),tmp_path)


def test_geography_download_rejects_arbitrary_url_before_network():
    from verdantrock_leads.search_planning.geography import download
    with pytest.raises(ValueError):download('https://127.0.0.1/private')
    with pytest.raises(ValueError):download('https://www.geoboundaries.org/?key=secret')


def test_geonames_ambiguous_alias_is_reported_not_used_to_merge_places():
    from verdantrock_leads.search_planning.geography import parse_geonames
    from verdantrock_leads.search_planning.catalog import load_catalog
    row=['1','Estate A','Estate A','Shared','1','103','P','PPLA','MY','','01','','','','100','','','UTC','2026-01-01']
    second=list(row);second[0]='2';second[1]=second[2]='Town B'
    a=parse_geonames('\t'.join(row)+'\n'+'\t'.join(second),'MY',load_catalog('config'))
    assert len(a['areas'])==2
    assert all('Shared' not in x['aliases'] for x in a['areas'])
    assert a['ambiguous_aliases']
