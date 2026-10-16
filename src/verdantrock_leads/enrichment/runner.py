"""Bounded pilot transactions; prior companies survive interruption or failure."""
from typing import Callable
from time import sleep
from sqlalchemy.orm import Session
from ..storage import make_engine
from .service import EnrichmentService
from .config import EnrichmentConfig


def run_pilot(database_url: str,settings: EnrichmentConfig,*,limit: int=5,probe_only: bool=False,
              industry_config=None,wire: Callable | None=None) -> list[dict]:
    if not 1<=limit<=settings.max_pilot_companies:raise ValueError('pilot_limit')
    engine=make_engine(database_url)
    try:
        with Session(engine) as session:
            candidates=[x for x in EnrichmentService(session,settings).list_companies()
                if x['country_code']=='MY' and x['region']=='Kuala Lumpur'][:limit]
        result=[]
        for candidate in candidates:
            if result and result[-1]['requests']:sleep(settings.min_interval_seconds)
            with Session(engine) as session,session.begin():
                report=EnrichmentService(session,settings,industry_config=industry_config).run(
                    candidate['company_id'],probe_only=probe_only,wire=wire)
            result.append(report)
            if report['status']=='cancelled':break
        return result
    finally:engine.dispose()
