"""Explicit initial catalog generator. Refuses to replace an existing catalog."""
from pathlib import Path
import yaml
from verdantrock_leads.search_planning.catalog import Catalog, stable_id

COUNTRIES = [
 ('SG','SGP','Singapore','en zh ms'),('MY','MYS','Malaysia','en ms zh'),
 ('ID','IDN','Indonesia','en id'),('VN','VNM','Vietnam','en vi'),
 ('TH','THA','Thailand','en th'),('PH','PHL','Philippines','en fil'),
 ('CN','CHN','China','zh en'),('AU','AUS','Australia','en'),
 ('AE','ARE','United Arab Emirates','en ar'),('US','USA','United States','en'),
 ('CA','CAN','Canada','en fr'),('DE','DEU','Germany','en de'),
 ('FR','FRA','France','en fr'),('IT','ITA','Italy','en it')]
# Fine-grained planning scope maps to the existing conservative classifier.
INDUSTRIES = [
 ('ready_mix_concrete_manufacturer','Ready Mix Concrete Manufacturer','商品混凝土生产企业','P1','ready_mix_concrete','ready mix concrete|ready mixed concrete|readymix concrete|rmc plant','konkrit siap bancuh|konkrit bancuh siap','商品混凝土|预拌混凝土'),
 ('concrete_batching_plant','Concrete Batching Plant','混凝土搅拌站','P1','ready_mix_concrete','concrete batching plant|concrete batch plant|batching plant','loji bancuhan konkrit','混凝土搅拌站|商砼'),
 ('precast_concrete_manufacturer','Precast Concrete Manufacturer','预制混凝土构件厂','P1','precast_concrete','precast concrete manufacturer|precast concrete|precast products','konkrit pratuang|konkrit pracetak','预制混凝土|预制构件'),
 ('spun_pile_manufacturer','Spun Pile Manufacturer','管桩生产企业','P1','precast_concrete','spun pile manufacturer|spun pile|spun piles|concrete piles','cerucuk konkrit','管桩'),
 ('concrete_pipe_manufacturer','Concrete Pipe Manufacturer','混凝土管生产企业','P1','precast_concrete','concrete pipe manufacturer|concrete pipe|concrete pipes','paip konkrit','混凝土管'),
 ('ggbfs_grinding_company','GGBFS Grinding Company','粒化高炉矿渣粉磨企业','P1','slag_and_admixtures','ggbfs|ggbs|ground granulated blast furnace slag|slag grinding','pengisaran sanga','矿渣粉磨'),
 ('slag_powder_manufacturer','Slag Powder Manufacturer','矿渣粉生产企业','P1','slag_and_admixtures','slag powder manufacturer|slag powder','serbuk sanga','矿渣粉|矿粉'),
 ('mineral_admixture_manufacturer','Mineral Admixture Manufacturer','矿物及复合掺合料生产企业','P1','slag_and_admixtures','mineral admixture manufacturer|mineral admixture|mineral admixtures|supplementary cementitious','bahan tambah mineral','矿物掺合料|复合掺合料'),
 ('cement_manufacturer','Cement Manufacturer','水泥生产企业','P2','cement','cement manufacturer|cement plant|cement factory|cement works','kilang simen|loji simen','水泥厂|水泥生产'),
 ('cement_grinding_plant','Cement Grinding Plant','水泥粉磨企业','P2','cement','cement grinding plant|cement grinding|cement mill','pengisaran simen','水泥粉磨'),
 ('concrete_products_manufacturer','Concrete Products Manufacturer','混凝土及水泥制品厂','P2','concrete_products','concrete product manufacturer|concrete products|concrete blocks|cement products','produk konkrit|produk simen','混凝土制品|水泥制品'),
 ('dry_mix_mortar_manufacturer','Dry Mix Mortar Manufacturer','干混砂浆生产企业','P2','dry_mix_mortar','dry mix mortar manufacturer|dry mix mortar|drymix mortar|mortar manufacturer','mortar kering|kilang mortar','干混砂浆|干粉砂浆'),
 ('building_materials_manufacturer','Building Materials Manufacturer','建筑材料制造商','P3','construction_materials','building materials manufacturer|construction materials manufacturer','pengilang bahan binaan','建筑材料制造'),
 ('building_materials_supplier','Building Materials Supplier','建材供应商','P3','construction_materials','building materials supplier|building material wholesaler','pembekal bahan binaan','建材供应商'),
 ('construction_materials_distributor','Construction Materials Distributor','建材经销商','P3','construction_materials','construction materials distributor','pengedar bahan binaan','建材经销商|建筑材料批发')]


def seed():
    legacy={x['id']:x for x in yaml.safe_load(Path('config/industries.yaml').read_text(encoding='utf-8'))}
    industries=[]; keywords=[]
    for identity,en,zh,p,old,eng,ms,chinese in INDUSTRIES:
        english=eng.split('|')
        industries.append(dict(id=identity,name_en=en,name_zh=zh,priority=p,keyword_group_id=identity,
            legacy_industry_id=old,synonyms=english[1:],exclusions=legacy[old]['exclude'].get('en',[]),
            business_role='distributor' if identity.endswith(('supplier','distributor')) else 'producer'))
        for language,texts in [('en',eng),('ms',ms),('zh',chinese)]:
            for text in texts.split('|'):
                adopted=text in legacy[old]['keywords'].get(language,[])
                keywords.append(dict(industry_id=identity,language=language,text=text,
                    status='legacy_approved' if adopted else 'reviewed',
                    evidence='Existing Task2 rule; no claim of linguistic accuracy' if adopted else 'Task5 user-specified English industry term'))
        for language,texts in legacy[old]['exclude'].items():
            for text in dict.fromkeys(texts):
                keywords.append(dict(industry_id=identity,language=language,text=text,kind='exclude',
                    status='legacy_approved',evidence='Existing Task2 exclusion rule'))
    for language,code,text in [('id','ID','beton siap pakai'),('vi','VN','bê tông thương phẩm'),
            ('th','TH','คอนกรีตผสมเสร็จ'),('fil','PH','tagagawa ng ready mix concrete')]:
        keywords.append(dict(industry_id='ready_mix_concrete_manufacturer',language=language,text=text,
            country_codes=[code],status='pending_review',evidence='Proposed translation, requires local industry reviewer'))
    def area(code,name,source,kind='city',parent=None,adm=None,aliases=(),url=None):
        return dict(country_code=code,name=name,source_id=source,kind=kind,parent_id=parent,admin_level=adm,
            aliases=list(aliases),source_url=url,source_license='CC-BY-4.0',identity_verified=True)
    kl=stable_id('area','MY:legacy-admin:Kuala Lumpur')
    johor=stable_id('area','MY:geonames-admin:MY.01')
    jakarta=stable_id('area','ID:geonames-admin:ID.04')
    hcm=stable_id('area','VN:geonames-admin:VN.79')
    areas=[
      area('MY','Kuala Lumpur Federal Territory','legacy-admin:Kuala Lumpur','admin',adm='ADM1',url='https://www.geoboundaries.org/api/current/gbOpen/MYS/ADM1/'),
      area('MY','Kuala Lumpur','geonames:1735161',parent=kl,adm='ADM1',aliases=['吉隆坡'],url='https://www.geonames.org/1735161/kuala-lumpur.html'),
      area('MY','Johor','geonames-admin:MY.01','admin',adm='ADM1',url='https://www.geonames.org/1732752/johor-bahru.html'),
      area('MY','Johor Bahru','geonames:1732752',parent=johor,aliases=['新山','Johor Baharu'],url='https://www.geonames.org/1732752/johor-bahru.html'),
      area('SG','Singapore','geonames:1880252','city_state',adm='ADM0',aliases=['新加坡','Singapore City'],url='https://www.geonames.org/1880252/singapore.html'),
      area('ID','Jakarta Special Capital Region','geonames-admin:ID.04','admin',adm='ADM1',url='https://www.geonames.org/1642911/jakarta.html'),
      area('ID','Jakarta','geonames:1642911',parent=jakarta,adm='ADM1',aliases=['雅加达'],url='https://www.geonames.org/1642911/jakarta.html'),
      area('VN','Ho Chi Minh Municipality','geonames-admin:VN.79','admin',adm='ADM1',url='https://www.geonames.org/1566083/ho-chi-minh-city.html'),
      area('VN','Ho Chi Minh City','geonames:1566083',parent=hcm,adm='ADM1',aliases=['胡志明市','Hồ Chí Minh'],url='https://www.geonames.org/1566083/ho-chi-minh-city.html')]
    areas[-1]['notes']='geoBoundaries ADM1 represents 2008; requires review against 2025 administrative changes.'
    return Catalog(countries=[dict(code=a,iso3=b,name=n,languages=langs.split(),priority=5 if a in {'SG','MY','ID','VN'} else 10)
                    for a,b,n,langs in COUNTRIES],areas=areas,industries=industries,keywords=keywords)

if __name__=='__main__':
    path=Path('config/global_catalog.yaml')
    if path.exists(): raise SystemExit('Catalog exists; refusing replacement')
    c=seed(); path.write_text(yaml.safe_dump(c.model_dump(mode='json'),sort_keys=False,allow_unicode=True),encoding='utf-8')
    print(f'Created catalog: {len(c.countries)} countries, {len(c.areas)} areas, {len(c.industries)} industries')
