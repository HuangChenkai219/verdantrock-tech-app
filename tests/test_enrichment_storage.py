"""Task 4 synthetic records; never open the real databases."""
import json
from pathlib import Path
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from verdantrock_leads.models import Base, Company, BusinessLocation


@pytest.fixture
def session(tmp_path):
    from verdantrock_leads.enrichment import models  # register additive tables
    engine = create_engine(f"sqlite:///{tmp_path / 'synthetic.sqlite3'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        c = Company(company_name='Alpha Concrete Sdn Bhd', normalized_name='alpha concrete',
                    country_code='MY', phone='+60311112222')
        s.add(c); s.flush()
        s.add(BusinessLocation(company_id=c.internal_id, latitude=3.1, longitude=101.7))
        s.flush()
        yield s, c


def proposal(company, **changes):
    from verdantrock_leads.enrichment.models import Proposal
    values = dict(company_id=company.internal_id, field_name='email', field_value='sales@alpha.test',
                  source_provider='manual', source_url='https://alpha.test/contact',
                  license_status='permitted', rights_basis='Company supplied information, CRM reuse authorized',
                  reviewer='test reviewer', confidence=0.95)
    return Proposal(**(values | changes))


def test_new_evidence_is_idempotent_and_links_canonical_field(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c = session; manager = EvidenceManager(s)
    e = manager.propose(proposal(c))
    assert manager.propose(proposal(c)).evidence_id == e.evidence_id
    a = manager.decide(e.evidence_id, 'accept', 'reviewer', 'Independent public contact confirmed')
    assert c.email == 'sales@alpha.test'
    assert manager.facts(c.internal_id)['email']['evidence_id'] == e.evidence_id
    assert a.actor == 'reviewer'


@pytest.mark.parametrize('provider,license_state,url', [
    ('google_places','permitted','https://alpha.test/'),
    ('osm','permitted','https://alpha.test/'),
    ('manual','unknown','https://alpha.test/'),
    ('manual','permitted','https://www.google.com/maps/search'),
])
def test_restricted_or_unknown_source_cannot_store_values(session,provider,license_state,url):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session
    with pytest.raises(ValueError):
        EvidenceManager(s).propose(proposal(c,source_provider=provider,license_status=license_state,source_url=url))
    assert c.email is None


def test_conflict_keeps_old_value_until_explicit_review(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session; manager=EvidenceManager(s)
    e=manager.propose(proposal(c,field_name='phone',field_value='+60399998888'))
    assert e.verification_status == 'conflict'
    assert c.phone == '+60311112222'
    with pytest.raises(ValueError,match='conflict'):
        manager.decide(e.evidence_id,'accept','operator','reason')
    manager.decide(e.evidence_id,'accept','operator','Corrected independently',resolve_conflict=True)
    assert c.phone == '+60399998888'


def test_undo_restores_value_and_retains_history(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    from verdantrock_leads.enrichment.models import FieldAction
    s,c=session; m=EvidenceManager(s); e=m.propose(proposal(c))
    a=m.decide(e.evidence_id,'accept','operator','reason')
    m.undo(a.id,'operator','Mistaken contact')
    assert c.email is None
    assert len(s.scalars(select(FieldAction)).all()) == 2
    assert e.verification_status == 'pending'


def test_stale_undo_and_duplicate_operation_are_rejected(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session; m=EvidenceManager(s); e=m.propose(proposal(c))
    a=m.decide(e.evidence_id,'accept','operator','reason',operation_id='fixed')
    with pytest.raises(ValueError): m.decide(e.evidence_id,'reject','operator','reason',operation_id='fixed')
    c.email='later@alpha.test';s.flush()
    with pytest.raises(ValueError,match='changed'): m.undo(a.id,'operator','reason')


def test_factory_evidence_does_not_create_or_merge_locations(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session;m=EvidenceManager(s)
    e=m.propose(proposal(c,field_name='factory_evidence',field_value='Website mentions a plant; exact facility unknown'))
    m.decide(e.evidence_id,'accept','operator','Published statement only')
    assert len(c.locations)==1
    assert c.verification_status == 'unverified'


def test_location_field_requires_owned_location_and_not_parent_address(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session;m=EvidenceManager(s)
    with pytest.raises(ValueError): m.propose(proposal(c,field_name='address',field_value='HQ address'))
    e=m.propose(proposal(c,field_name='address',field_value='1 Test Road',business_location_id=c.locations[0].id))
    m.decide(e.evidence_id,'accept','operator','This specific plant address')
    assert c.locations[0].address=='1 Test Road'


def test_website_proposals_require_stored_permission(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session
    with pytest.raises(ValueError):
        EvidenceManager(s).propose(proposal(c,source_provider='official_website'))


def test_additive_migration_backups_and_preserves_0004(tmp_path):
    import sqlite3
    from alembic import command
    from alembic.config import Config
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    path=tmp_path/'migration.sqlite3'; root=Path(__file__).resolve().parents[1]
    cfg=Config(str(root/'alembic.ini'));cfg.set_main_option('script_location',str(root/'migrations'))
    cfg.set_main_option('sqlalchemy.url',f'sqlite:///{path}')
    command.upgrade(cfg,'0004')
    with sqlite3.connect(path) as con: con.execute("INSERT INTO provider_identifiers VALUES ('google_places','synthetic-id','t','t')")
    app=load_config(root/'config');app.app.database_url=f'sqlite:///{path}'
    result=migrate(app)
    # migrate() intentionally upgrades to the current head, including Task5's additive tables.
    assert result['revision']=='0007'
    assert Path(result['backup']).exists()
    with sqlite3.connect(path) as con:
        assert con.execute('select source_record_id from provider_identifiers').fetchone()[0]=='synthetic-id'
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert con.execute("select name from sqlite_master where name='field_evidence'").fetchone()
        assert con.execute("select name from sqlite_master where name='planning_executions'").fetchone()


def test_undo_survives_session_reload(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session;m=EvidenceManager(s);e=m.propose(proposal(c));a=m.decide(e.evidence_id,'accept','operator','reason')
    action_id=a.id;s.commit();s.expire_all()
    m.undo(action_id,'operator','reason')
    assert c.email is None


def test_country_change_and_location_country_rejected(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session
    with pytest.raises(ValueError):EvidenceManager(s).propose(proposal(c,field_name='country_code',field_value='US'))
    with pytest.raises(ValueError):EvidenceManager(s).propose(proposal(c,field_name='phone',field_value='not-a-phone'))


def test_rejecting_active_approved_value_requires_undo(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session;m=EvidenceManager(s);e=m.propose(proposal(c));m.decide(e.evidence_id,'accept','op','reason')
    with pytest.raises(ValueError):m.decide(e.evidence_id,'reject','op','reason')
    assert c.email=='sales@alpha.test'


def test_overture_label_alone_is_not_a_license(session):
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    s,c=session
    with pytest.raises(ValueError):EvidenceManager(s).propose(proposal(c,source_provider='overture'))
