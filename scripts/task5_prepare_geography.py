"""Bounded official geography checks for Task5; no business or Google queries."""
from pathlib import Path
import json
from verdantrock_leads.search_planning.catalog import CatalogStore
from verdantrock_leads.search_planning.geography import download,attach_boundary,fetch_country_areas


def main():
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    directory=Path('data/diagnostics');directory.mkdir(parents=True,exist_ok=True)
    store=CatalogStore(Path('config/global_catalog.yaml'));catalog=store.load();results=[]
    for code,adm in [('SG','ADM0'),('MY','ADM1'),('ID','ADM1'),('VN','ADM1')]:
        country=catalog.country(code)
        try:
            meta=json.loads(download(f'https://www.geoboundaries.org/api/current/gbOpen/{country.iso3}/{adm}/',max_mb=1))
            (directory/f'task5_{country.iso3}_boundary_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
            geo=json.loads(download(meta['simplifiedGeometryGeoJSON'],max_mb=8))
            names=[f.get('properties',{}).get('shapeName') for f in geo.get('features',[])]
            print(json.dumps({'country':code,'source_feature_names':names},ensure_ascii=False))
            requested={'SG':['Singapore'],'MY':['Kuala Lumpur','Johor'],'ID':['Jakarta'],'VN':['Ho Chi Minh City']}[code]
            for name in requested:
                a=catalog.area(name,code)
                options={'Singapore':['Singapore'],'Kuala Lumpur':['Kuala Lumpur','Wilayah Persekutuan Kuala Lumpur'],
                    'Johor':['Johor'],'Jakarta':['Jakarta Special Capital Region','Jakarta Raya','DKI Jakarta','Jakarta','Daerah Khusus Ibukota Jakarta'],
                    'Ho Chi Minh City':['Ho Chi Minh city','Ho Chi Minh City','Ho Chi Minh','Hồ Chí Minh']}[name]
                matching=[x for x in names if x and x.casefold() in {v.casefold() for v in options}]
                if len(matching)!=1:
                    results.append({'name':name,'country':code,'status':'needs_configuration','reason':'boundary_name_not_uniquely_resolved'});continue
                b=attach_boundary(a,meta,geo,Path('data/geography'),feature_name=matching[0],expected_iso3=country.iso3,stale=code=='VN')
                if a.parent_id and catalog.area(a.parent_id).admin_level==a.admin_level:
                    parent=catalog.area(a.parent_id);parent.boundary=b.model_copy(deep=True);parent.status=a.status
                results.append({'name':name,'country':code,'status':a.status,'boundary':b.model_dump(mode='json')})
        except (ValueError,KeyError):
            results.append({'country':code,'status':'geographic_fetch_failed','reason':'metadata_license_geometry_or_network_check_failed'})
    # One small country gazetteer to exercise actual country -> administrative/city import.
    try:
        imported=fetch_country_areas(catalog,'SG',max_areas=100)
        path=directory/'task5_sg_geonames_import.json';path.write_text(json.dumps(imported,ensure_ascii=False,indent=2),encoding='utf-8')
        store.save(catalog)
        count=store.import_areas(imported['areas'])
        results.append({'gazetteer_country':'SG','added':count,**{k:v for k,v in imported.items() if k!='areas'}})
    except ValueError:
        store.save(catalog);results.append({'gazetteer_country':'SG','status':'import_requires_review'})
    (directory/'task5_geography_validation.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(results,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
